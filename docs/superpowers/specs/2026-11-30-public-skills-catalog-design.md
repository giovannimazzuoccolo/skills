# Public Agent Skills Catalog Design

## Intent

Create `giovannimazzuoccolo/skills` as a public, versioned home for the `cold-shower` and `what-macgyver-will-do` Agent Skills. The repository should make both skills easy to install with the Skills CLI and eligible for discovery on skills.sh.

## Goals

- Preserve both existing `SKILL.md` files unchanged.
- Use the canonical `skills/<name>/SKILL.md` layout.
- Add a README with installation commands for the full catalog and individual OpenCode installation.
- Publish the repository and skill contents under the MIT license.
- Create an initial commit, push to GitHub, and publish a `v1.0.0` release.
- Validate that the Skills CLI discovers exactly both skills.

## Non-goals

- Rewrite, expand, or otherwise change skill behavior.
- Publish npm packages, plugin manifests, skill packs, CI workflows, or a website.
- Add custom skills.sh grouping for a two-skill catalog.

## Constraints

- Source files remain untouched in `~/.config/opencode/skills/`.
- Each skill's frontmatter `name` must match its parent directory.
- GitHub CLI is authenticated as `giovannimazzuoccolo`.
- The repository name `giovannimazzuoccolo/skills` is available.
- The installed GitHub CLI lacks `gh skill publish`; publishing will use normal Git commands and `gh release create`.

## Approaches Considered

1. **Root-level skill folders:** Supported by fallback discovery, but less canonical than a `skills/` catalog.
2. **Separate repositories:** Adds unnecessary repository and release overhead for two related skills.
3. **Chosen — single catalog under `skills/`:** Matches the official Skills CLI discovery convention and keeps installation simple.

## Repository Structure

```text
skills/
├── .gitignore
├── LICENSE
├── README.md
├── docs/
│   └── superpowers/
│       ├── plans/
│       │   └── 2026-11-30-public-skills-catalog.md
│       └── specs/
│           └── 2026-11-30-public-skills-catalog-design.md
└── skills/
    ├── cold-shower/
    │   └── SKILL.md
    └── what-macgyver-will-do/
        └── SKILL.md
```

## Publishing and Validation

- Run `npx skills add . --list` locally and require both exact skill names in the output.
- Compare each published `SKILL.md` byte-for-byte with its source and require no differences.
- Create the public GitHub repository with `origin` pointing to `git@github.com:giovannimazzuoccolo/skills.git`.
- Add relevant repository topics and create a `v1.0.0` release with generated notes.
- Verify repository visibility, remote URL, release, and remote CLI discovery.
- Test a project-scoped installation from GitHub into a temporary directory without changing globally installed skills.

## Remaining Builder Decisions

- Exact README wording and repository description.
- Commit message and release title, while preserving the approved structure and validation requirements.
