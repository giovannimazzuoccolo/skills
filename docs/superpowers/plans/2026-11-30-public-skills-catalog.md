# Public Agent Skills Catalog Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish `cold-shower` and `what-macgyver-will-do` in a public, installable GitHub repository at `giovannimazzuoccolo/skills`.

**Architecture:** A single GitHub repository uses the canonical `skills/<name>/SKILL.md` catalog layout. The skill files are copied unchanged, accompanied by a README and MIT license, committed to `main`, and distributed through a `v1.0.0` GitHub release.

**Tech Stack:** Markdown, YAML frontmatter, Git, GitHub CLI (`gh`), Skills CLI (`npx skills`).

**Spec:** `docs/superpowers/specs/2026-11-30-public-skills-catalog-design.md`

## Global Constraints

- Repository path: `/Users/gio/skills`.
- GitHub repository: `giovannimazzuoccolo/skills`, public.
- Default branch: `main`.
- Remote URL: `git@github.com:giovannimazzuoccolo/skills.git`.
- Skill paths: `skills/cold-shower/SKILL.md` and `skills/what-macgyver-will-do/SKILL.md`.
- Published skill files must remain byte-for-byte identical to `~/.config/opencode/skills/<name>/SKILL.md`.
- Each skill's frontmatter `name` must match its directory: `cold-shower` and `what-macgyver-will-do`.
- License: MIT.
- Initial release tag: `v1.0.0`.
- Do not modify globally installed skills during installation testing.

## Review Focus

- **Discovery failure from an invalid folder/name pairing:** `npx skills add . --list` must show both exact skill names.
- **Source drift while copying:** `diff -u` against both source files must produce no output.
- **Invalid YAML frontmatter:** the same CLI discovery check must accept both files without errors.
- **Accidental private repository or wrong remote:** `gh repo view` must report `PUBLIC` and the approved repository URL.
- **Missing versioned release:** `gh release view v1.0.0` must succeed and target `main`.

---

### Task 1: Build the Local Catalog

**Files:**
- Create: `README.md`
- Create: `LICENSE`
- Create: `.gitignore`
- Create: `skills/cold-shower/SKILL.md`
- Create: `skills/what-macgyver-will-do/SKILL.md`
- Create: `docs/superpowers/specs/2026-11-30-public-skills-catalog-design.md`
- Create: `docs/superpowers/plans/2026-11-30-public-skills-catalog.md`

**Interfaces:**
- Consumes: the two approved source skill files under `~/.config/opencode/skills/`.
- Produces: a local repository tree that the Skills CLI can inspect and Git can commit.

- [ ] **Step 1: Create the two skill copies unchanged**

Write `skills/cold-shower/SKILL.md` from `~/.config/opencode/skills/cold-shower/SKILL.md` and `skills/what-macgyver-will-do/SKILL.md` from `~/.config/opencode/skills/what-macgyver-will-do/SKILL.md`, preserving all bytes.

- [ ] **Step 2: Verify both copies match their sources**

Run:

```bash
diff -u ~/.config/opencode/skills/cold-shower/SKILL.md skills/cold-shower/SKILL.md
diff -u ~/.config/opencode/skills/what-macgyver-will-do/SKILL.md skills/what-macgyver-will-do/SKILL.md
```

Expected: both commands exit 0 with no output.

- [ ] **Step 3: Add repository documentation and license**

Create `README.md` with:
- A short catalog introduction.
- A skill table describing `cold-shower` and `what-macgyver-will-do`.
- `npx skills add giovannimazzuoccolo/skills` to install the catalog.
- `npx skills add giovannimazzuoccolo/skills --skill cold-shower -g -a opencode` and the equivalent command for `what-macgyver-will-do`.
- A link to `https://skills.sh/giovannimazzuoccolo/skills`.
- A MIT license reference.

Create `LICENSE` with the standard MIT text and copyright holder `Giovanni Mazzuoccolo`. Create `.gitignore` containing `.DS_Store`.

- [ ] **Step 4: Confirm the approved design and plan are present**

Run:

```bash
test -f docs/superpowers/specs/2026-11-30-public-skills-catalog-design.md
test -f docs/superpowers/plans/2026-11-30-public-skills-catalog.md
```

Expected: both commands exit 0.

- [ ] **Step 5: Validate Skills CLI discovery locally**

Run:

```bash
npx --yes skills add . --list
```

Expected: output lists exactly `cold-shower` and `what-macgyver-will-do`, with no invalid-skill warnings.

---

### Task 2: Initialize and Commit the Repository

**Files:**
- Modify: Git metadata under `.git/`
- Commit: all Task 1 files

**Interfaces:**
- Consumes: the validated local catalog from Task 1.
- Produces: a clean `main` branch with one initial commit.

- [ ] **Step 1: Initialize Git on `main`**

Run:

```bash
git init -b main
```

Expected: Git reports initialization of an empty repository on `main`.

- [ ] **Step 2: Stage and commit the catalog**

Run:

```bash
git add .
git commit -m "Publish initial agent skills catalog"
```

Expected: commit succeeds using the configured `giovannimazzuoccolo` identity.

- [ ] **Step 3: Verify a clean working tree and expected tracked files**

Run:

```bash
git status --short
git ls-files
```

Expected: `git status --short` prints nothing; tracked files include both `SKILL.md` paths, `README.md`, `LICENSE`, `.gitignore`, the design, and the plan.

---

### Task 3: Publish and Verify GitHub Distribution

**Files:**
- Modify: GitHub repository settings and releases
- No additional local source files

**Interfaces:**
- Consumes: the committed `main` branch from Task 2.
- Produces: a public GitHub repository, configured topics, and a `v1.0.0` release.

- [ ] **Step 1: Create and push the public repository**

Run:

```bash
gh repo create giovannimazzuoccolo/skills --public --source=. --remote=origin --push --description "A public catalog of reusable Agent Skills by Giovanni Mazzuoccolo"
```

Expected: GitHub creates the repository, configures `origin`, and pushes `main`.

- [ ] **Step 2: Add discoverability topics**

Run:

```bash
gh repo edit --add-topic agent-skills,skills,ai-agents,opencode
```

Expected: command exits 0.

- [ ] **Step 3: Publish the initial release**

Run:

```bash
gh release create v1.0.0 --target main --title "v1.0.0" --generate-notes
```

Expected: GitHub creates the `v1.0.0` release targeting `main`.

- [ ] **Step 4: Verify repository visibility and remote**

Run:

```bash
gh repo view giovannimazzuoccolo/skills --json nameWithOwner,visibility,url,defaultBranchRef,sshUrl
```

Expected: `nameWithOwner` is `giovannimazzuoccolo/skills`, `visibility` is `PUBLIC`, `url` is `https://github.com/giovannimazzuoccolo/skills`, `defaultBranchRef.name` is `main`, and `sshUrl` is `git@github.com:giovannimazzuoccolo/skills.git`.

- [ ] **Step 5: Verify the release**

Run:

```bash
gh release view v1.0.0 --repo giovannimazzuoccolo/skills --json tagName,targetCommitish,url
```

Expected: command exits 0 and reports tag `v1.0.0` targeting `main`.

- [ ] **Step 6: Verify remote Skills CLI discovery**

Run:

```bash
npx --yes skills add giovannimazzuoccolo/skills --list
```

Expected: output lists exactly `cold-shower` and `what-macgyver-will-do`.

- [ ] **Step 7: Test an isolated OpenCode installation**

Run:

```bash
test_dir=$(mktemp -d /private/var/folders/b5/3x84l6yd4kl5b09jznzyjpx00000gn/T/opencode/skills-install.XXXXXX)
cd "$test_dir"
npx --yes skills add giovannimazzuoccolo/skills --skill '*' -a opencode -y
find . -path '*/skills/cold-shower/SKILL.md' -o -path '*/skills/what-macgyver-will-do/SKILL.md'
cd /Users/gio/skills
rm -rf "$test_dir"
```

Expected: installation exits 0 and `find` prints both installed `SKILL.md` paths.
