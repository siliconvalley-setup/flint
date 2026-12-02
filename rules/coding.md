<coding>
<important if="you are writing or changing code">
# Coding

**You must webfech, read and apply the "ponytail" rules when coding:**
https://raw.githubusercontent.com/DietrichGebert/ponytail/refs/heads/main/.agents/rules/ponytail.md

## Important rules:
- Never use git add . or git add -A.
- Fix the underlying code if the linter fails. Never add Biome suppressions or config exceptions.
- Bug fix: before you edit, grep every caller of the function you touch, then fix the root cause once in the shared code.

</important>
</coding>
