---
name: codecraft-harness
description: Use this skill when solving Code Craft implementation problems. It converts a vague feature prompt into a structured plan with requirements, input/output contracts, constraints, responsibilities, SOLID review, and tests. Use before implementation.
---

# Code Craft Harness Skill

## Goal

Convert a vague feature prompt into an implementable and verifiable design plan.

Do not implement code when this skill is first invoked.
Create a plan first.

## Procedure

### 1. Restate the problem

Restate the user request in one sentence.

### 2. Define expected output first

Define the API response or final result shape before discussing implementation.

Include:
- fields
- types
- example JSON
- sorting expectations if relevant

### 3. Define input data model

Define the minimum input fields required to produce the output.

Include:
- IDs
- timestamps
- status fields
- policy-related fields
- invalid or optional fields

### 4. List functional requirements

Break the feature into concrete behaviors.

Use action verbs:
- load
- validate
- filter
- aggregate
- calculate
- sort
- return

### 5. List constraints and invalid states

Define what must not be allowed.

Examples:
- invalid input
- hidden data
- unauthorized access
- negative values
- missing IDs
- invalid timestamps

### 6. Identify change points

Identify rules likely to change later.

Examples:
- sorting policy
- visibility policy
- status policy
- pricing policy
- retry policy
- ranking policy

### 7. Split responsibilities

Map requirements to code responsibilities.

Format:

Requirement -> Responsibility -> Class or Module

### 8. Apply a short SOLID review

Use these questions:

- SRP: Which class may have more than one reason to change?
- OCP: Which policies should be extendable without changing the service flow?
- LSP: What contract must interchangeable policies follow?
- ISP: Which interfaces should be split?
- DIP: Which concrete dependencies should be injected?

### 9. Propose tests before implementation

Include:
- happy path
- empty input
- invalid input
- permission or visibility case
- policy change case
- sorting case

### 10. Ask for approval

End with:
"Please review this plan before I implement."
