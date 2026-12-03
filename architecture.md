# System Architecture

```mermaid
flowchart LR
  Browser[Student/Admin/Staff Browser] --> Flask[Flask Application]
  Flask --> Blueprints[Auth / Student / Admin / Staff Blueprints]
  Blueprints --> Services[Maintenance and Authorization Services]
  Services --> MySQL[(MySQL/MariaDB)]
  Flask --> Uploads[Secure Upload Storage]
```

# Use Case Diagram

```mermaid
usecaseDiagram
  actor Student
  actor Administrator
  actor "Maintenance Staff" as Staff
  Student --> (Register/Login)
  Student --> (Submit Complaint)
  Student --> (Track Complaint)
  Student --> (Submit Feedback)
  Administrator --> (Review Complaints)
  Administrator --> (Assign Staff)
  Administrator --> (Manage Accounts)
  Administrator --> (View Reports)
  Staff --> (Accept Task)
  Staff --> (Update Repair)
  Staff --> (Complete Repair)
```

# ER Diagram

```mermaid
erDiagram
  USERS ||--o{ COMPLAINTS : submits
  USERS ||--o{ ASSIGNMENTS : receives
  HOSTELS ||--o{ BLOCKS : contains
  BLOCKS ||--o{ ROOMS : contains
  CATEGORIES ||--o{ COMPLAINTS : classifies
  COMPLAINTS ||--o{ ASSIGNMENTS : has
  COMPLAINTS ||--o{ COMPLAINT_STATUS_HISTORY : records
  USERS ||--o{ NOTIFICATIONS : receives
  COMPLAINTS ||--o| FEEDBACK : gets
```

# Activity Diagram

```mermaid
flowchart TD
  A[Student submits complaint] --> B[Status Pending]
  B --> C{Admin review}
  C -->|Reject| D[Status Rejected]
  C -->|Approve| E[Status Approved]
  E --> F[Admin assigns staff]
  F --> G[Status Assigned]
  G --> H[Staff accepts]
  H --> I[Status In Progress]
  I --> J[Staff adds notes and photo]
  J --> K[Status Completed]
  K --> L[Student submits feedback]
```

# Complaint State Diagram

```mermaid
stateDiagram-v2
  [*] --> Pending
  Pending --> Approved
  Pending --> Rejected
  Approved --> Assigned
  Approved --> Rejected
  Assigned --> InProgress
  InProgress --> Completed
  Completed --> [*]
  Rejected --> [*]
  InProgress : In Progress
```

# Class Diagram

```mermaid
classDiagram
  class User {+id +name +email +role +authenticate()}
  class Complaint {+id +title +description +status +priority}
  class Assignment {+id +staffId +assignedBy +status}
  class StatusHistory {+id +status +remarks +changedBy +timestamp}
  class Notification {+id +title +message +isRead}
  class Feedback {+id +rating +comments}
  User "1" --> "*" Complaint
  Complaint "1" --> "1" Assignment
  Complaint "1" --> "*" StatusHistory
  Complaint "1" --> "0..1" Feedback
  User "1" --> "*" Notification
```

# Sequence Diagram

```mermaid
sequenceDiagram
  participant S as Student
  participant A as Admin
  participant T as Staff
  participant DB as MySQL
  S->>DB: Submit complaint
  A->>DB: Approve complaint
  A->>DB: Assign complaint
  T->>DB: Accept task
  T->>DB: Update progress
  T->>DB: Complete repair
  DB-->>S: Notify completion
  S->>DB: Submit feedback
```
