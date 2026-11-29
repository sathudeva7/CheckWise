# Specification Quality Checklist: iPhone message checks

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-11-29
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic (no implementation details)
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## Notes

- Both clarifications resolved 2026-11-29: on-phone masking through the app's own "Check message"
  action (Q1: B), and one broad wake-up word with the on-device filter inside the action, so the
  coverage target is the existing 98% filter gate (Q2). The broad word must be confirmed on a real
  iPhone first; a fallback is recorded under Assumptions.
- Platform features the user experiences directly (share sheet, Shortcuts automation, Messages
  Junk folder, Settings switch) are named because they are the feature, not a design choice. The
  only code paths named are `rules.py` (required by constitution V) and the spec 002 check it reuses,
  as in specs 001 and 002.
- A constitution amendment (native iPhone code, iPhone as a demo channel) is recorded under
  Assumptions as a prerequisite for planning.
