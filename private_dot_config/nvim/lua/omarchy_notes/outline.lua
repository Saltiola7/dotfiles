local M = {}

local function list_item(node)
  return node and node:type():match("^(%l+_list)%d$")
end

local function bounds(node)
  local first, _, last, col = node:range()
  return first, last + (col > 0 and 1 or 0)
end

local function sibling(node, direction)
  local adjacent = direction < 0 and node:prev_named_sibling() or direction > 0 and node:next_named_sibling()
  if list_item(adjacent) == list_item(node) then
    return adjacent
  end
end

function M.branch(action)
  local buf = vim.api.nvim_get_current_buf()
  local row, col = unpack(vim.api.nvim_win_get_cursor(0))
  local tree = vim.treesitter.get_parser(buf, "norg"):parse(true)[1]:root()
  local node = tree:named_descendant_for_range(row - 1, col, row - 1, col)
  while node and not list_item(node) do
    node = node:parent()
  end
  assert(node, "Place the cursor on an outline item")
  local first, last = bounds(node)
  local lines = function(a, b)
    return vim.api.nvim_buf_get_lines(buf, a, b, false)
  end
  local function replace(a, b, content, cursor)
    vim.api.nvim_buf_set_lines(buf, a, b, false, content)
    vim.api.nvim_win_set_cursor(0, { cursor + 1, 0 })
  end
  if action == "zoom" then
    local err = require("narrow").to_range(buf, first + 1, last, {
      mode = "conceal", motion_confinement = true,
    })
    assert(not err, err)
  elseif action == "fold" then
    vim.api.nvim_win_set_cursor(0, { first + 1, 0 })
    vim.cmd.normal({ "za", bang = true })
  elseif action == "up" or action == "down" then
    assert(not require("narrow").is_narrowed(buf), "Widen before moving a branch")
    local other = assert(sibling(node, action == "up" and -1 or 1), "No sibling in that direction")
    local a, b = bounds(other)
    if action == "up" then
      replace(a, last, vim.list_extend(vim.list_extend(lines(first, last), lines(b, first)), lines(a, b)), a)
    else
      replace(first, b, vim.list_extend(vim.list_extend(lines(a, b), lines(last, a)), lines(first, last)),
        first + b - last)
    end
  else
    assert(not require("narrow").is_narrowed(buf), "Widen before reparenting a branch")
    local parent = node:parent()
    local indent = action == "indent"
    assert(indent and sibling(node, -1) or not indent and list_item(parent) == list_item(node),
      indent and "Indent requires a preceding sibling" or "Branch has no list parent")
    local content = lines(first, last)
    local function shift(item)
      if not list_item(item) then
        return
      end
      local row, col = item:range()
      local index = row - first + 1
      if index >= 1 and index <= #content then
        local line = content[index]
        local marker = line:sub(col + 1, col + 1)
        local count = assert(tonumber(item:type():sub(-1)))
        assert(count + (indent and 1 or -1) <= 6 and count + (indent and 1 or -1) >= 1,
          "Outline depth must be between one and six")
        content[index] = line:sub(1, col) .. (indent and marker or "") .. line:sub(col + (indent and 1 or 2))
      end
      for child in item:iter_children() do
        shift(child)
      end
    end
    shift(node)
    if indent then
      replace(first, last, content, first)
    else
      local _, finish = bounds(parent)
      replace(first, finish, vim.list_extend(lines(last, finish), content), finish - #content)
    end
  end
end

return M
