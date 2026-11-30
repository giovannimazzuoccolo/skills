# Giovanni's Agent Skills

A public catalog of reusable [Agent Skills](https://agentskills.io/) for AI coding agents.

## Skills

| Skill | Purpose |
| --- | --- |
| [`cold-shower`](skills/cold-shower/SKILL.md) | Runs a quick maintenance and ROI reality-check before building a new feature. |
| [`what-macgyver-will-do`](skills/what-macgyver-will-do/SKILL.md) | Finds practical escape routes when you are blocked, using evidence and resources already available. |

## Install

Install the catalog with the [Skills CLI](https://skills.sh/):

```bash
npx skills add giovannimazzuoccolo/skills
```

Install one skill globally for OpenCode:

```bash
npx skills add giovannimazzuoccolo/skills --skill cold-shower -g -a opencode
npx skills add giovannimazzuoccolo/skills --skill what-macgyver-will-do -g -a opencode
```

Install both skills globally for OpenCode:

```bash
npx skills add giovannimazzuoccolo/skills --skill '*' -g -a opencode
```

## Discover

Browse the catalog at [skills.sh/giovannimazzuoccolo/skills](https://skills.sh/giovannimazzuoccolo/skills). Skills appear there automatically after they are installed through the Skills CLI.

## Repository layout

```text
skills/
├── cold-shower/
│   └── SKILL.md
└── what-macgyver-will-do/
    └── SKILL.md
```

## License

[MIT](LICENSE) © 2026 Giovanni Mazzuoccolo
