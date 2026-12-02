# 🚿 Giovanni's Agent Skills

Small, sharp skills that help AI coding agents think before they build—and find a way out when stuck.

## ✨ What’s inside

| Skill | What it does |
| --- | --- |
| 🚿 [`cold-shower`](skills/cold-shower/SKILL.md) | A quick reality check before you build: is it worth the maintenance? |
| 📎 [`what-macgyver-will-do`](skills/what-macgyver-will-do/SKILL.md) | Turns dead ends into next steps using what you already have.<br><br><img src="https://gifdb.com/images/branded/high/man-in-front-of-airplane-macgyver-approved-v2i6cxfure1gzfvn.gif" alt="MacGyver Approved" width="360"> |
| 🧠⚡ [`neuralyzer`](skills/neuralyzer/SKILL.md) | Builds a replacement memory for your review, then genuinely resets supported agent sessions after approval.<br><br><img src="https://media.giphy.com/media/R7m04yMaGWVeE/giphy.gif" alt="Men in Black neuralyzer" width="360"> |

## ⚡ Install

Grab the whole catalog with the [Skills CLI](https://skills.sh/):

```bash
npx skills add giovannimazzuoccolo/skills
```

Want just one? Install it globally for OpenCode:

```bash
npx skills add giovannimazzuoccolo/skills --skill cold-shower -g -a opencode
npx skills add giovannimazzuoccolo/skills --skill what-macgyver-will-do -g -a opencode
npx skills add giovannimazzuoccolo/skills --skill neuralyzer -g -a opencode
```

Or take all three:

```bash
npx skills add giovannimazzuoccolo/skills --skill '*' -g -a opencode
```

## 🔎 Find them online

Browse the catalog on [skills.sh](https://skills.sh/giovannimazzuoccolo/skills).

## 🗂️ Layout

```text
skills/
├── cold-shower/
│   └── SKILL.md
├── what-macgyver-will-do/
│   └── SKILL.md
└── neuralyzer/
    ├── SKILL.md
    ├── README.md
    ├── agents/
    │   └── openai.yaml
    ├── scripts/
    │   └── neuralyzer
    └── references/
        └── memory-template.md
```

## 📄 License

[MIT](LICENSE) © 2026 Giovanni Mazzuoccolo
