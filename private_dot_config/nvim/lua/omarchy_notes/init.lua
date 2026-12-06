local M = {}
local workspace = require("omarchy_notes.workspace")
local outline = require("omarchy_notes.outline")
local api = vim.api

local function guarded(fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok then
      vim.notify(tostring(err), vim.log.levels.WARN, { title = "Notes" })
    end
  end
end

function M.setup(root)
  root = root or (vim.fs.normalize(vim.fn.expand("~/Documents/Neorg")))
  local function open(path, row, win)
    workspace.open(root)
    assert(workspace.note(root, path), "Note is no longer available")
    if win then
      assert(api.nvim_win_is_valid(win), "Notes window has closed")
      assert(workspace.note(root, api.nvim_buf_get_name(api.nvim_win_get_buf(win))), "Notes window is no longer on a note")
      api.nvim_set_current_win(win)
    end
    vim.cmd.edit({ args = { path }, magic = { file = false, bar = false } })
    if row then
      api.nvim_win_set_cursor(0, { math.min(row, api.nvim_buf_line_count(0)), 0 })
      vim.cmd.normal({ "zv", bang = true })
    end
  end
  local function home()
    workspace.open(root)
    local path = workspace.seed(root, "index.norg", "* Notes\n\n{:$/inbox:}[Inbox]\n{:$/practice:}[Practice outline]\n\n<leader>n opens the Notes menu.\n")
    workspace.seed(root, "inbox.norg", "* Inbox\n")
    workspace.seed(root, "practice.norg", table.concat({
      "@document.meta", "title: Practice outline", "categories: [", "  learning", "]", "@end", "",
      "* Practice outline", "- First branch #project/practice", "-- Child", "--- Grandchild",
      "---- Fourth level", "- Second branch", "-- Another child", "", "* ( ) Sample agenda task", "",
      "Use the Notes > Outline menu to fold, move, reparent or zoom a branch.", "",
    }, "\n"))
    open(path)
  end

  require("neorg").setup({
    lazy_loading = false,
    load = {
      ["core.defaults"] = {},
      ["core.concealer"] = {},
      ["core.dirman"] = { config = { workspaces = { notes = root }, open_last_workspace = false } },
      ["core.journal"] = { config = { workspace = "notes" } },
      ["external.many-mans"] = { config = { metadata_fold = false, code_fold = false } },
    },
  })
  api.nvim_create_user_command("NotesHome", guarded(home), { desc = "Open private Notes index" })

  local function picker(title, items, select)
    if #items == 0 then
      vim.notify("No matches", vim.log.levels.INFO, { title = title })
      return
    end
    Snacks.picker.pick({
      title = title, items = items, format = "text", preview = "none",
      confirm = guarded(function(p, item)
        if item then
          p:close()
          select(item)
        end
      end),
    })
  end
  local function pick_notes(title, items)
    picker(title, items, function(item)
      open(item.path, item.row)
    end)
  end
  local function list()
    local notes = workspace.scan(workspace.open(root))
    for _, note in ipairs(notes) do
      note.text = note.title
    end
    return notes
  end
  local function current()
    workspace.open(root)
    local path = api.nvim_buf_get_name(0)
    assert(workspace.note(root, path), "Open a workspace note first")
    return path
  end
  local function prompt(label, fn)
    vim.ui.input({ prompt = label }, guarded(function(value)
      if value and value ~= "" then
        fn(value)
      end
    end))
  end
  local function new_name(value)
    assert(#value <= 100 and value:match("^[%w][%w_%- ]*$") and not value:match(" $"),
      "Use letters, numbers, spaces, hyphens or underscores")
    return value .. ".norg"
  end
  local actions = {
    { "i", "Index", home },
    { "f", "Find note by title", function() pick_notes("Find note", list()) end },
    { "n", "New note", function()
      prompt("Note name: ", function(name)
        local path = root .. "/" .. new_name(name)
        assert(not vim.uv.fs_lstat(path), "Note already exists")
        open(workspace.seed(workspace.open(root), new_name(name), "* " .. name .. "\n"))
      end)
    end },
    { "s", "Search workspace text", function()
      Snacks.picker.grep({ cwd = workspace.open(root), glob = "*.norg", title = "Search notes" })
    end },
    { "c", "Capture to inbox", function()
      prompt("Capture: ", function(value)
        assert(not value:find("[%c]"), "Capture must be one line")
        local path = workspace.seed(workspace.open(root), "inbox.norg", "* Inbox\n")
        open(path)
        api.nvim_buf_set_lines(0, -1, -1, false, { "- " .. value })
        vim.cmd.update()
      end)
    end },
    { "j", "Today's journal", function() vim.cmd.Neorg({ "journal", "today" }) end },
    { "p", "Practice outline", function() open(root .. "/practice.norg") end },
    { "h", "Neorg help", function() vim.cmd.help("neorg") end },
    { "l", "Insert note link", function()
      local path = current()
      picker("Insert link", list(), function(item)
        assert(current() == path, "Original note is no longer active")
        local target = item.path:sub(#root + 2, -6)
        assert(not target:find("[{}:%[%]\\%c]"), "Filename requires unsupported Norg escaping")
        api.nvim_put({ "{:$/" .. target .. ":}" }, "c", true, true)
      end)
    end },
    { "b", "Backlinks", function()
      local path, rows = current(), {}
      for _, note in ipairs(list()) do
        for _, link in ipairs(note.links) do
          if link.target == path then
            table.insert(rows, { path = note.path, row = link.row, text = note.title .. ":" .. link.row })
          end
        end
      end
      pick_notes("Backlinks (saved notes)", rows)
    end },
    { "t", "Inline tags and categories", function()
      local tags = {}
      local function add(key, note, row)
        tags[key] = tags[key] or {}
        table.insert(tags[key], { path = note.path, row = row, text = note.title .. (row and ":" .. row or "") })
      end
      for _, note in ipairs(list()) do
        for tag, lines in pairs(note.tags) do
          for row in pairs(lines) do add("#" .. tag, note, row) end
        end
        for _, category in ipairs(note.categories) do
          if type(category) == "string" then add("Category: " .. category, note) end
        end
      end
      local choices = vim.tbl_keys(tags)
      table.sort(choices)
      picker("Tags and categories", vim.tbl_map(function(key) return { text = key } end, choices), function(item)
        pick_notes(item.text, tags[item.text])
      end)
    end },
    { "a", "Agenda (heading tasks)", function()
      local extras = require("neorg.core").modules.get_module("external.many-mans")
      local states = {}
      for name, symbol in pairs(extras["task-man"].state_to_symbol_mapping) do states[symbol] = name end
      local rows = {}
      for _, note in ipairs(list()) do
        for _, task in ipairs(note.tasks) do
          local state = states[task.state]
          if state and state ~= "done" and state ~= "cancelled" then
            table.insert(rows, {
              path = note.path, row = task.row, text = state .. " · " .. task.title .. " · " .. note.title,
            })
          end
        end
      end
      pick_notes("Agenda (saved heading tasks)", rows)
    end },
    { "r", "Rename note and update links", function()
      local source = current()
      prompt("New note name (no extension): ", function(name)
        local _, saved = workspace.rename(root, source, name)
        vim.notify(saved and "Note renamed; links updated" or "Note renamed. Some link edits are still in modified buffers.",
          saved and vim.log.levels.INFO or vim.log.levels.WARN)
      end)
    end },
    { "g", "Open local link graph", function()
      current()
      require("omarchy_notes.graph").start(root, api.nvim_get_current_win(), open)
    end },
  }
  for _, op in ipairs({
    { "f", "Fold/unfold branch", "fold" }, { "k", "Move branch up", "up" }, { "j", "Move branch down", "down" },
    { "l", "Indent branch", "indent" }, { "h", "Outdent branch", "outdent" }, { "z", "Zoom into branch", "zoom" },
  }) do
    table.insert(actions, { "o" .. op[1], op[2], function() outline.branch(op[3]) end })
  end
  table.insert(actions, { "ow", "Widen outline", function() require("narrow").widen(0) end })
  local function mappings(buf)
    if not workspace.note(root, api.nvim_buf_get_name(buf)) then return end
    require("which-key").add({
      { "<leader>n", group = "Notes", buffer = buf },
      { "<leader>no", group = "Outline", buffer = buf },
    })
    for _, action in ipairs(actions) do
      vim.keymap.set("n", "<leader>n" .. action[1], guarded(action[3]), { buffer = buf, desc = action[2] })
    end
  end
  api.nvim_create_autocmd("FileType", { pattern = "norg", callback = function(event) mappings(event.buf) end })
  api.nvim_create_autocmd("BufEnter", { pattern = "*.norg", callback = function(event)
    local dirman = require("neorg.core").modules.get_module("core.dirman")
    local name = workspace.note(root, api.nvim_buf_get_name(event.buf)) and "notes" or "default"
    if dirman.get_current_workspace()[1] ~= name then dirman.set_workspace(name) end
  end })
  if vim.bo.filetype == "norg" then mappings(api.nvim_get_current_buf()) end
end

return M
