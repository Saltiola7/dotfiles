local function grammar(repo, commit, language, scanner)
  local function run(args, cwd)
    local result = vim.system(args, { cwd = cwd, text = true }):wait()
    assert(result.code == 0, result.stderr)
  end
  return {
    repo,
    commit = commit,
    build = function(plugin)
      local target = "parser/" .. language .. ".so"
      vim.fn.mkdir(plugin.dir .. "/parser", "p")
      if scanner then
        run({ "cc", "-O2", "-fPIC", "-Isrc", "-c", "src/parser.c", "-o", "parser/grammar.o" }, plugin.dir)
        run({ "c++", "-O2", "-fPIC", "-shared", "-Isrc", scanner, "parser/grammar.o", "-o", target }, plugin.dir)
        vim.uv.fs_unlink(plugin.dir .. "/parser/grammar.o")
      else
        run({ "cc", "-O2", "-fPIC", "-shared", "-Isrc", "src/parser.c", "-o", target }, plugin.dir)
      end
    end,
  }
end

return {
  {
    "nvim-neorg/neorg",
    commit = "a09e0bb9b32e2d0406d4503ae8c1a7ad2ca83eae",
    rocks = false,
    cmd = "NotesHome",
    ft = "norg",
    init = function()
      vim.filetype.add({ extension = { norg = "norg" } })
    end,
    dependencies = {
      { "nvim-neorg/lua-utils.nvim", commit = "e565749421f4bbb5d2e85e37c3cef9d56553d8bd" },
      { "nvim-neotest/nvim-nio", commit = "edcc181a875301dd21840189aa2f2f9ad69fc172" },
      { "pysan3/pathlib.nvim", commit = "a0d3dbbe00ce6a546426b1aed3838a82fe6bfc42" },
      "MunifTanjim/nui.nvim",
      "folke/snacks.nvim",
      "folke/which-key.nvim",
      { "juniorsundar/neorg-extras", commit = "6e5f33c6e3be0a72134dde576fd95c8ca018f531" },
      { "sakakibara/narrow.nvim", commit = "046cf7a62bc533ccf68ec45fb84c28d6ff32e47c" },
      grammar("nvim-neorg/tree-sitter-norg", "aa1a1a7ded81a094cc3d5cb14bea6f34b86d8688", "norg", "src/scanner.cc"),
      grammar("nvim-neorg/tree-sitter-norg-meta", "6f0510cc516a3af3396a682fbd6655486c2c9d2d", "norg_meta"),
    },
    config = function()
      require("omarchy_notes").setup()
    end,
  },
}
