<ripgrep>
<important if="you search file contents or file names">
# rg: ripgrep 16.0.0 + PCRE2

`rg`, not `grep`. All syntax below is 16.0.0; `--in`, `--in0`, `-G`, `--max-bytes` and POSIX glob classes (`-g '[[:upper:]]*'`) need ≥ 16 (`rg --version`).
Config (`$RIPGREP_CONFIG_PATH`): `--hidden --glob=!.git --smart-case --max-columns=150 --max-columns-preview`.

## Call
- `rg [flags] 'PATTERN' <path>…`: always name a path (`./` = cwd). With no path, rg reads stdin when it is a socket or pipe (seen in this Bash tool) and hangs to the timeout. `rg --files` is exempt.
- A file named as a path skips ignore rules, globs and `--max-filesize`; a named directory is filtered as usual.
- Single-quote pattern and globs. Leading `-` → `-e`. `'` inside the pattern → `\x27`.
- Path list: `--in <file>`, `--in -` (one path per line), `--in0 -` (NUL-separated). Empty list → exit 2 `requires at least one path` = earlier stage found nothing.
  - Both terms in one file: `rg -l0 'A' ./ | rg --in0 - 'B'`
  - Changed files only: `git diff --name-only -z --relative --diff-filter=d | rg --in0 - 'PAT'`

## grep habits that break
- Operators are bare: `a|b`, `(x)`, `x+`, `x?`. The grep forms `a\|b`, `\(x\)`, `x\+`, `x\?` match the literal characters: silent miss.
- Recursion is the default: drop `-r`/`-R`. `-rn` replaces each match with `n` in the output.
- `--include`/`--exclude`/`--exclude-dir` (exit 2) → `-g 'G'` / `-G 'G'` / `-G 'dir'`.
- `-L` = follow symlinks → `--files-without-match`. `-h` = help → `-I`. `-s` = case-sensitive.

## Regex (Rust `regex`, Unicode on)
- Code or other literal text → `-F`. Without it `| ( ) [ ] { } + ? * . ^ $` are operators: `interface{}`, `main(` = exit 2 parse error. One literal character → `\` before it.
- Look-around, backreference → `-P` (check: `rg --pcre2-version`). `-P` is no fix for code text: it reads `()` as an empty group, so `main() {` matches `main {` and misses the call.
- Cross-line → `-U`; `\n` needs it (without: exit 2; under `-P`: silent miss). `.` crosses lines only with `(?s)`.
- `\d \w \s \b` are Unicode: `\d` matches `٣`. ASCII → `[0-9]`, `(?-u:\w)`, or `--no-unicode`.
- Capture → `(?<name>…)`; print it: `-o -r '${name}'` (`$1x` = group `1x`; write `${1}x`).
- CRLF file: `x$` misses → `--crlf`.
- `exceeds size limit` (repeated Unicode class, e.g. `\pL{5000}`) → `--regex-size-limit 1G`.
- Smart-case (config): lowercase pattern ignores case; any uppercase letter makes it exact → `-i`.

## Scope
- `-t ts`, `-T md` (`rg --type-list`; no `astro` type → `-g '*.astro'`). `-t` goes by file name: a script without extension is missed. Include `-g 'G'`, exclude `-G 'G'` (replaces `-g '!G'`). Later glob wins. One include glob = allow-list for every file.
- Glob with `/` anchors at cwd, not at the path argument → `-g '**/src/*.ts'`. Subtree `-g 'dir/**'`. `-G 'dir'` prunes `dir` at any depth.
- File head only: `--max-bytes N`, e.g. `rg -m1 --max-bytes 512 '^title:' docs`.

## Output
- Volume unknown → `-c` or `-l` first, then the files. `-c` counts lines, `--count-matches` counts hits, `--stats` adds totals. Run cap → `| head -N`; `-m N` caps per file.
- No line numbers when piped → `-n`. Many hits per file → `--heading` (path printed once).
- Config cuts lines at 150 columns: `[... omitted end of long line]` = cut, not line end → `-M0` on that file. `-o` prints only the match; a match over 150 columns is cut too. `--json` ignores the cut.
- `-C N` prints up to 2N+1 lines per hit: use it on a narrowed search. `--vimgrep` prints the line once per match (quadratic): use `-n`.

## Result
- Exit 0 = hit, 1 = no hit, 2 = error (hits can still print): never read it as absent. `| head` replaces the exit code, so stderr is the only error signal: keep it visible.
- 0 hits ≠ absent. Recheck: literal (`-F`), case (`-i`), then filters:
  - gitignored or hidden → `-uu` (big tree: add `-G 'node_modules'`), or name the file. `.git/` → name the path.
  - Tree without `.git`: `.gitignore` is not applied → `--no-require-git`.
  - Symlink → `-L`. NUL-byte file: skipped silently in a directory search, prints `binary file matches` when named → `--binary` to find it, `-a` to print its lines (raw bytes). UTF-16 without BOM → `-E utf-16le`. Compressed → `-z`.
  - `rg --files <path>` lists searched files; `--debug` names the filter that skipped one.
- Slow or timeout → narrow first (path, `-t`, `--max-filesize 1M`): the same broad search times out again.

## Other tool
- Code shape (declaration vs call) → `ast-grep`, only when rg regex cannot match it.
</important>
</ripgrep>
