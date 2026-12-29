---
name: not-sql-tuning
tags: [skill, negative]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

posts 테이블 100만 행에서 `SELECT * FROM posts WHERE status='PUBLISHED' ORDER BY created_at DESC LIMIT 20`이 느려. 어떤 인덱스를 만들면 될지 알려 줘.
