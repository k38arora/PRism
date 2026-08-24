# PROJ-310 — Restrict project deletion to workspace admins

## Description
Any member of a workspace can currently delete a project, and last month a
contractor on a trial seat deleted a client's production project by accident.
Recovery took two days. Deletion should be limited to workspace admins.

Note that projects are already scoped to a workspace — a member of workspace A
cannot see workspace B's projects at all. This ticket is specifically about the
admin/member distinction inside a single workspace.

## Acceptance Criteria
- AC-1: Only a user with the admin role in the project's workspace can delete a project.
- AC-2: A non-admin attempting the delete receives HTTP 403.
- AC-3: The Delete project button is not rendered for non-admin users.

## Comments
- security-ravi: Please gate this on the server. Hiding the button is a UX nicety, not a control — anyone can hit the endpoint directly.
- dev-tom: There's already an assertWorkspaceAdmin helper in src/auth/permissions.ts from the billing work, worth reusing.
