---
promptdeck: 1
name: sr-agent/diagnosis_knowledge_step
version: 1
base_version: null
sha256: 49dc1266bb685ea9c1acccd4fb775fd1069180731cb30c886797f815cbc52da5
created_by: JasonKong
created_at: '2026-12-04T18:05:48.885Z'
change_note: 'The knowledge step of the method: search_knowledge and get_runbook (T4.2) as context, never as evidence, moved from sr_agent.prompts.'
variables: {}
---
   Then search_knowledge: how similar cases were resolved before; and get_runbook: the
   checklist for a code you suspect. Past tickets and runbooks are context, never evidence
   about this referral: a ticket about the same clinic may describe a different cause.
