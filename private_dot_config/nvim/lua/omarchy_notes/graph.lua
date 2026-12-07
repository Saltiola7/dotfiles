local M = {}
local workspace = require("omarchy_notes.workspace")
local job
local directory = vim.fs.dirname(debug.getinfo(1, "S").source:sub(2))

local function layout(notes, root, generation)
  local commands, paths, nodes, edges = { "digraph notes {" }, {}, {}, {}
  assert(#notes <= 300, "The graph supports up to 300 notes")
  for i, note in ipairs(notes) do
    paths[note.path] = i
    nodes[i] = { id = generation .. "-" .. i, title = vim.fn.strcharpart(note.title, 0, 160) }
    table.insert(commands, "n" .. i)
  end
  for i, note in ipairs(notes) do
    local seen = {}
    for _, link in ipairs(note.links) do
      local target = paths[link.target]
      if target and not seen[target] then
        seen[target] = true
        table.insert(edges, { i, target })
        assert(#edges <= 1500, "The graph supports up to 1,500 links")
        table.insert(commands, ("n%d -> n%d"):format(i, target))
      end
    end
  end
  table.insert(commands, "}")
  -- DOT sees only generated IDs, never user text or paths.
  local result = vim.system({ "dot", "-Tplain" }, { stdin = table.concat(commands, "\n"), text = true }):wait(3000)
  assert(result.code == 0, "Graphviz could not lay out the notes graph")
  local width, height = result.stdout:match("^graph %S+ (%S+) (%S+)")
  height, width = assert(tonumber(height)), assert(tonumber(width))
  for index, x, y in result.stdout:gmatch("\nnode n(%d+) (%S+) (%S+)") do
    local node = nodes[tonumber(index)]
    node.x, node.y = tonumber(x) * 160 + 48, (height - tonumber(y)) * 96 + 24
  end
  local selections = {}
  for i, note in ipairs(notes) do
    local stat = assert(workspace.note(root, note.path))
    assert(nodes[i].x and nodes[i].y, "Graphviz omitted a node")
    selections[nodes[i].id] = { path = note.path, ino = stat.ino, dev = stat.dev }
  end
  return { nodes = nodes, edges = edges, width = width * 160 + 96, height = height * 96 + 48 }, selections
end

function M.start(root, win, open)
  if job then vim.fn.jobstop(job) end
  local generation, selections, pending = 0, {}, ""
  job = vim.fn.jobstart({ "python3", "-I", "-u", directory .. "/graph.py" }, {
    on_stdout = function(id, data)
      if job ~= id then return end
      for i, piece in ipairs(data) do
        pending = pending .. piece
        if i < #data then
          local line = pending
          pending = ""
          local file = line:match("^browser (.+)$")
          if file then
            vim.system({ "xdg-open", file }, { stdout = false, stderr = false }, function(result)
              if result.code ~= 0 then
                vim.schedule(function() vim.notify("Could not launch notes graph browser", vim.log.levels.WARN) end)
              end
            end)
          elseif line == "snapshot" then
            generation = generation + 1
            selections = {}
            local ok, graph, candidates = pcall(function()
              return layout(workspace.scan(root), root, generation)
            end)
            if ok then selections = candidates end
            vim.fn.chansend(id, (ok and vim.json.encode(graph) or "null") .. "\n")
          else
            local chosen = selections[line:match("^open (%d+%-%d+)$") or ""]
            local stat = chosen and workspace.note(root, chosen.path)
            local ok = stat and stat.ino == chosen.ino and stat.dev == chosen.dev and pcall(open, chosen.path, nil, win)
            if ok then
              vim.system({ "omarchy-launch-or-focus", "omarchy-neorg-notes", "true" }, { stdout = false, stderr = false })
            end
            vim.fn.chansend(id, ok and "true\n" or "false\n")
          end
        end
      end
    end,
    on_exit = function(id)
      if job == id then job = nil end
    end,
  })
  assert(job > 0, "Could not start local notes graph")
end

return M
