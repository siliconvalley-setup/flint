<ripgrep>
<important if="you search file contents or file names">
# rg: ripgrep 16 + PCRE2

`rg`, not `grep`. `--in`, `--in0`, `-G`, `--max-bytes` and POSIX glob classes (`-g '[[:upper:]]*'`) need rg ≥ 16 (`rg --version`).

## Call
- `rg [flags] 'PATTERN' <path>…`: always name a path (`./` = cwd). Without one rg reads stdin when the Bash tool hands it a socket or pipe, and hangs to the timeout (`rg --files` is exempt).
- A named file skips ignore rules, globs and `--max-filesize`; a named directory does not.
- Single-quote pattern and globs. Leading `-` → `-e`. `'` inside the pattern → `\x27`.
- Path list: `--in <file>`, `--in -` (one path per line), `--in0 -` (NUL-separated). Empty list → exit 2 `requires at least one path` = earlier stage found nothing. One listed file prints no path: add `-H`.
  - Both terms in one file: `rg -l0 'A' ./ | rg --in0 - -H 'B'`
  - Changed tracked files: `git diff HEAD --name-only -z --relative --diff-filter=d | rg --in0 - -H 'PAT'`

## grep habits that break
- Operators are bare: `a|b`, `(x)`, `x+`, `x?`. The grep forms `a\|b`, `\(x\)`, `x\+`, `x\?` match the literal characters: silent miss.
- Recursion is the default: drop `-r`/`-R`. `-rn` replaces each match with `n` in the output.
- `--include`/`--exclude`/`--exclude-dir` (exit 2) → `-g 'G'` / `-G 'G'` / `-G 'dir'`.

## Regex (Rust `regex`, Unicode on)
- Code or other literal text → `-F`. Without it `| ( ) [ { + ? * . ^ $` are operators: `interface{}`, `main(` = exit 2 parse error. One literal character → `\` before it.
- Look-around, backreference → `-P` (check: `rg --pcre2-version`). `-P` is no fix for code text: it reads `()` as an empty group, so `main() {` matches `main {` and misses the call.
- Cross-line → `-U`; `\n` needs it (without: exit 2; under `-P`: silent miss). `.` crosses lines only under `-U` with `(?s)` or `--multiline-dotall`.
- `\d \w \s \b` are Unicode: `\d` matches `٣`. ASCII → `[0-9]`, `(?-u:\w)`, or `--no-unicode`.
- Capture → `(?<name>…)`; print it: `-o -r '${name}'` (`$1x` = group `1x`; write `${1}x`).
- CRLF file: `x$` misses → `--crlf`.
- `exceeds size limit` (repeated Unicode class, e.g. `\pL{5000}`) → `--regex-size-limit 1G`.
- Smart-case (config): lowercase pattern ignores case; any uppercase letter makes it exact → `-i`.

## Scope
- `-t ts`, `-T md` (no `astro` type → `-g '*.astro'`). `-t` goes by file name: a script without extension is missed. Include `-g 'G'`, exclude `-G 'G'` (replaces `-g '!G'`). Later glob wins. One include glob = allow-list for every file.
- Glob with `/` is anchored at cwd and matches nothing under an absolute path argument: start it with `**/` → `-g '**/src/*.ts'`, subtree `-g '**/dir/**'`. `-G 'dir'` prunes `dir` at any depth.
- File head only: `--max-bytes N`, e.g. `rg -m1 --max-bytes 512 '^title:' docs`.

## Output
- Volume unknown → `-c` or `-l` first, then the files. `-c` counts lines, `--count-matches` counts hits. Run cap → `| head -N`; `-m N` caps per file.
- No line numbers when piped → `-n`. Many hits per file → `--heading`.
- Config prints only the first 150 columns of a long line: `[... omitted end of long line]` = cut, not line end; the match can sit past it → `-o` (match only; cut at 150 too, marker `[... 0 more matches]`) or `-M0` on that file. `--json` ignores the cut.
- `-C N` prints up to 2N+1 lines per hit: use it on a narrowed search. `--vimgrep` prints the line once per match (quadratic): use `-n`.

## Result
- Exit 0 = hit, 1 = no hit, 2 = error (hits can still print): never read it as absent. `| head` replaces the exit code, so stderr is the only error signal: keep it visible.
- 0 hits ≠ absent. Recheck: literal (`-F`), case (`-i`), then filters:
  - gitignored or hidden → `-uu` (big tree: add `-G 'node_modules'`), or name the file. `.git/` → name the path.
  - Tree without `.git`: `.gitignore` is not applied → `--no-require-git`.
  - Symlink → `-L`. NUL-byte file: search stops at the NUL; later hits are lost, in silence unless a hit came first (`WARNING: stopped searching binary file`) or the file is named (`binary file matches`) → `--binary` to find it, `-a` to print its lines (raw bytes). UTF-16 without BOM → `-E utf-16le`. Compressed → `-z`.
  - `rg --files <path>` lists searched files; `--debug` names the filter that skipped one.
- Slow or timeout → narrow first (path, `-t`, `--max-filesize 1M`): the same broad search times out again.

## Other tool
- Code shape (declaration vs call) → `ast-grep`, only when rg regex cannot match it.
</important>
</ripgrep>
