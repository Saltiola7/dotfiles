local M = {}
local uv = vim.uv

function M.open(root)
  if uv.fs_lstat(root) == nil then
    vim.fn.mkdir(vim.fs.dirname(root), "p", 448)
    assert(uv.fs_mkdir(root, 448), "Could not create notes workspace")
  end
  local real = uv.fs_realpath(root)
  local stat = real == root and uv.fs_stat(root)
  assert(stat and stat.type == "directory" and stat.uid == uv.getuid() and bit.band(stat.mode, 63) == 0,
    "Notes directory must be owned by you and inaccessible to other users")
  return root
end

function M.note(root, path)
  if not path:match("%.norg$") or path:sub(1, #root + 1) ~= root .. "/" or uv.fs_realpath(path) ~= path then
    return false
  end
  local stat = uv.fs_stat(path)
  return stat and stat.type == "file" and stat or false
end

function M.seed(root, name, content)
  local path = root .. "/" .. name
  if not uv.fs_lstat(path) then
    local fd = assert(uv.fs_open(path, "wx", 384), "Could not create note")
    local written = uv.fs_write(fd, content, 0)
    uv.fs_close(fd)
    assert(written == #content, "Could not finish writing note")
  end
  assert(M.note(root, path), "Note is not a regular workspace file")
  return path
end

local function read(path, size)
  local fd = assert(uv.fs_open(path, "r", 0), "Could not read workspace note")
  local text = uv.fs_read(fd, size + 1, 0)
  uv.fs_close(fd)
  assert(text and #text == size and not text:find("\0", 1, true), "Workspace note changed or is not text")
  return text
end

local function resolve(root, source, link)
  local path
  if vim.startswith(link, "$/") then
    path = root .. "/" .. link:sub(3)
  elseif vim.startswith(link, "$notes/") then
    path = root .. "/" .. link:sub(8)
  elseif vim.startswith(link, "/") then
    path = link
  elseif not link:match("^[$~]") then
    path = vim.fs.dirname(source) .. "/" .. link
  end
  return path and vim.fs.normalize(path .. (path:match("%.norg$") and "" or ".norg"), { expand_env = false })
end

local function in_verbatim(node)
  while node do
    if node:type() == "ranged_verbatim_tag_content" then return true end
    node = node:parent()
  end
  return false
end

function M.scan(root)
  local paths, total = {}, 0
  for name, kind in vim.fs.dir(root, { depth = 12, skip = function(dir)
    return not vim.fs.basename(dir):match("^%.")
  end }) do
    if kind == "file" and not vim.fs.basename(name):match("^%.") and name:match("%.norg$") then
      table.insert(paths, root .. "/" .. name)
      assert(#paths <= 1000, "Notes workspace exceeds 1,000 files")
    end
  end
  table.sort(paths)
  local notes = {}
  local query = vim.treesitter.query.parse("norg", [[
    (link_location file: (link_file_text) @link)
    (paragraph_segment) @text
    [(heading1) (heading2) (heading3) (heading4) (heading5) (heading6)] @heading
    (ranged_verbatim_tag name: (tag_name) @_name content: (ranged_verbatim_tag_content) @meta
      (#eq? @_name "document.meta"))
  ]])
  for _, path in ipairs(paths) do
    local stat = assert(M.note(root, path), "Unsafe workspace note")
    total = total + stat.size
    assert(stat.size <= 1024 * 1024 and total <= 16 * 1024 * 1024, "Notes workspace exceeds scan limits")
    local text = read(path, stat.size)
    local tree = vim.treesitter.get_string_parser(text, "norg"):parse()[1]:root()
    local note = {
      path = path,
      title = vim.fs.basename(path):sub(1, -6),
      categories = {},
      tags = {}, links = {}, tasks = {}, text = text,
    }
    local lines = vim.split(text, "\n", { plain = true })
    for id, node in query:iter_captures(tree, text) do
      local capture = query.captures[id]
      local row, col, erow, ecol = node:range()
      if capture == "link" and erow == row then
        local value = vim.treesitter.get_node_text(node, text)
        local target = resolve(root, path, value)
        if target then
          table.insert(note.links, { target = target, row = row + 1, col = col, last = ecol })
        end
      elseif capture == "heading" then
        local state, title = lines[row + 1]:match("^%s*%*+ %((.?)%)%s+(.+)")
        if state then
          table.insert(note.tasks, { state = state == "" and " " or state, title = title, row = row + 1 })
        end
      elseif capture == "meta" then
        local value = vim.treesitter.get_node_text(node, text)
        local metadata = vim.treesitter.get_string_parser(value, "norg_meta"):parse()[1]:root()
        for pair in metadata:iter_children() do
          if pair:type() == "pair" and pair:named_child_count() > 1 then
            local key, val = pair:named_child(0), pair:named_child(1)
            key = vim.treesitter.get_node_text(key, value)
            if key == "title" then
              local title = vim.trim(vim.treesitter.get_node_text(val, value))
              if title ~= "" then note.title = title end
            elseif key == "categories" then
              if val:type() == "array" then
                for child in val:iter_children() do
                  if child:named() then
                    table.insert(note.categories, vim.trim(vim.treesitter.get_node_text(child, value)))
                  end
                end
              elseif val:type() == "string" then
                table.insert(note.categories, vim.trim(vim.treesitter.get_node_text(val, value)))
              end
            end
          end
        end
      elseif capture == "text" and not in_verbatim(node) then
        local value = vim.treesitter.get_node_text(node, text)
        for tag in (" " .. value):gmatch("[^%w_/#\\%-]#([%w_%-][%w_/%-]*)") do
          note.tags[tag] = note.tags[tag] or {}
          note.tags[tag][row + 1] = true
        end
      end
    end
    table.insert(notes, note)
  end
  return notes
end

function M.rename(root, source, stem)
  assert(M.note(root, source) and stem:match("^[%w][%w_%- ]*$") and #stem <= 100 and not stem:match(" $"),
    "Use a note name with letters, numbers, spaces, hyphens or underscores")
  local target = vim.fs.dirname(source) .. "/" .. stem .. ".norg"
  local relative = target:sub(#root + 2, -6)
  assert(not relative:find("[{}:%[%]\\%c]"), "Destination cannot be represented as a Norg link")
  assert(not uv.fs_lstat(target) and vim.fn.bufnr(target) == -1, "Rename destination already exists")
  for _, buf in ipairs(vim.api.nvim_list_bufs()) do
    if vim.startswith(vim.api.nvim_buf_get_name(buf), root .. "/") then
      assert(not vim.bo[buf].modified, "Save workspace buffers before renaming")
    end
  end
  local changes, buffers = {}, {}
  for _, note in ipairs(M.scan(root)) do
    for _, link in ipairs(note.links) do
      if link.target == source then
        changes[note.path] = changes[note.path] or {}
        table.insert(changes[note.path], link)
      end
    end
    if changes[note.path] or note.path == source then
      local buf = vim.fn.bufadd(note.path)
      vim.fn.bufload(buf)
      local eol = vim.bo[buf].fileformat == "dos" and "\r\n" or "\n"
      local current = table.concat(vim.api.nvim_buf_get_lines(buf, 0, -1, false), eol)
        .. (vim.bo[buf].endofline and eol or "")
      assert(current == note.text and not vim.bo[buf].modified and vim.bo[buf].modifiable and not vim.bo[buf].readonly,
        "Workspace buffer is not writable or differs from disk")
      buffers[note.path] = buf
    end
  end
  local source_buf = assert(buffers[source], "Source is not indexed")
  -- Hard link first: an existing destination can never be overwritten.
  assert(uv.fs_link(source, target), "Could not claim rename destination")
  local renamed = pcall(vim.api.nvim_buf_set_name, source_buf, target)
  if not renamed or not uv.fs_unlink(source) then
    if renamed then
      pcall(vim.api.nvim_buf_set_name, source_buf, source)
    end
    uv.fs_unlink(target)
    error("Could not rename note")
  end
  local replacement = "$/" .. relative
  local saved = true
  for path, links in pairs(changes) do
    vim.bo[buffers[path]].buflisted = true
    for i = #links, 1, -1 do
      local link = links[i]
      vim.api.nvim_buf_set_text(buffers[path], link.row - 1, link.col, link.row - 1, link.last, { replacement })
    end
    local ok = pcall(vim.api.nvim_buf_call, buffers[path], function() vim.cmd.update() end)
    saved = saved and ok and not vim.bo[buffers[path]].modified
  end
  return target, saved
end

return M
