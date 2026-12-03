# Requirements

## Functional Requirements

1. Students can register, authenticate, submit complaints, view status/history, receive notifications, and give feedback.
2. Administrators can review complaints, set priority, approve/reject, assign staff, manage accounts, buildings, blocks, rooms, categories, reports, and CSV exports.
3. Maintenance staff can view assigned tasks, accept work, save progress, upload completion photos, complete repairs, and manage profiles.
4. Status changes are restricted to valid lifecycle transitions and recorded with timestamps and responsible users.

## Non-Functional Requirements

- Passwords use Werkzeug hashing.
- Database access uses parameterized queries.
- Mutating forms use CSRF tokens.
- Uploads are type and size constrained.
- The interface is responsive and accessible.
- Database tables use InnoDB, utf8mb4, foreign keys, and indexes.
