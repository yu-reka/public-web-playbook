---
name: qa-gate-1
tags: [skill, qa-gate]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

PR 하나 병합하기 전에 QA를 하려고 해. 어떤 순서로 확인하고 통과/보류를 판정할지 진행해 줘.
