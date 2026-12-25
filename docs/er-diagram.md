# ER diagram

สร้างจาก model ใน `backend/app/models` แสดงทุกตาราง คอลัมน์ กุญแจ และความสัมพันธ์

```mermaid
erDiagram
  assignments ||--o{ assignment_schedules : assignment_id
  sections ||--o{ assignment_schedules : section_id
  courses ||--o{ assignments : course_id
  users |o--o{ audit_logs : actor_id
  users |o--o{ audit_logs : target_user_id
  users ||--o| avatars : user_id
  assignments ||--o{ base_files : assignment_id
  submissions ||--o| ai_checks : submission_id
  users |o--o{ ai_checks : reviewed_by
  submissions ||--o| code_analysis : submission_id
  users ||--o{ courses : teacher_id
  sections ||--o{ enrollments : section_id
  users ||--o{ enrollments : user_id
  submissions |o--o| execution_jobs : submission_id
  trial_runs |o--o| execution_jobs : trial_id
  submissions ||--o| grades : submission_id
  users |o--o{ grades : graded_by
  users ||--o{ notifications : user_id
  assignments ||--o{ reference_files : assignment_id
  users ||--o{ report_exports : user_id
  assignments |o--o{ report_exports : assignment_id
  sections |o--o{ report_exports : section_id
  assignments ||--o{ rubric_previews : assignment_id
  users ||--o{ rubric_previews : user_id
  courses ||--o{ sections : course_id
  users ||--o{ sections : teacher_id
  similarity_results ||--o{ similarity_details : result_id
  submission_files ||--o{ similarity_details : first_file_id
  submission_files ||--o{ similarity_details : second_file_id
  similarity_runs ||--o{ similarity_results : run_id
  submissions ||--o{ similarity_results : first_id
  submissions ||--o{ similarity_results : second_id
  users |o--o{ similarity_results : reviewed_by
  assignments ||--o{ similarity_runs : assignment_id
  users |o--o{ similarity_runs : created_by
  submissions ||--o{ submission_files : submission_id
  assignments ||--o{ submissions : assignment_id
  users ||--o{ submissions : user_id
  sections |o--o{ submissions : section_id
  users |o--o{ system_settings : updated_by
  assignments ||--o{ test_cases : assignment_id
  execution_jobs ||--o{ test_results : job_id
  test_cases |o--o{ test_results : test_case_id
  assignments ||--o{ trial_runs : assignment_id
  users ||--o{ trial_runs : user_id
  users ||--o| user_roles : user_id
  roles ||--o{ user_roles : role_id
  assignment_schedules {
    integer assignment_id PK, FK
    integer section_id PK, FK
    datetime opens_at
    datetime due_at
    datetime late_until
  }
  ai_checks {
    integer id PK
    integer submission_id FK, UK
    string status
    string token
    datetime lease_until
    integer tries
    string model_version
    string outcome
    numeric percent
    string level
    jsonb reasons
    jsonb traces
    jsonb features
    string review
    text note
    integer reviewed_by FK
    datetime reviewed_at
    datetime created_at
    datetime finished_at
  }
  assignments {
    integer id PK
    integer course_id FK
    string title
    text description
    string allowed_languages
    string status
    integer max_score
    integer late_penalty_percent
    integer max_attempts
    integer time_limit_ms
    integer memory_limit_mb
    integer tests_version
    jsonb rubric
    integer rubric_version
    string ai_policy
  }
  audit_logs {
    biginteger id PK
    datetime created_at
    string action
    integer actor_id FK
    integer target_user_id FK
    string ip_address
    jsonb detail
  }
  avatars {
    integer id PK
    integer user_id FK, UK
    string storage_name UK
    integer size
    string sha256
    datetime updated_at
  }
  base_files {
    integer id PK
    integer assignment_id FK
    string language
    string path
    string storage_name UK
    integer size
    string sha256
  }
  code_analysis {
    integer id PK
    integer submission_id FK, UK
    string status
    string token
    datetime lease_until
    integer tries
    string tool
    string version
    jsonb issues
    datetime created_at
    datetime finished_at
  }
  courses {
    integer id PK
    string code
    string name
    integer teacher_id FK
    boolean is_closed
  }
  enrollments {
    integer id PK
    integer section_id FK
    integer user_id FK
  }
  execution_jobs {
    integer id PK
    integer submission_id FK, UK
    integer trial_id FK, UK
    string status
    datetime created_at
    string token
    datetime lease_until
    datetime available_at
    integer tries
    integer done_tests
    integer total_tests
    string verdict
    integer tests_version
    text compile_output
    datetime finished_at
  }
  grades {
    integer submission_id PK, FK
    numeric auto_score
    jsonb breakdown
    numeric override_score
    text override_reason
    text feedback
    integer graded_by FK
    datetime graded_at
  }
  notifications {
    integer id PK
    integer user_id FK
    string kind
    integer target_id
    jsonb data
    datetime created_at
    datetime read_at
  }
  reference_files {
    integer id PK
    integer assignment_id FK
    string language
    integer solution
    string path
    string storage_name UK
    integer size
    string sha256
  }
  report_exports {
    integer id PK
    integer user_id FK
    string format
    integer assignment_id FK
    integer section_id FK
    jsonb section_ids
    string status
    datetime created_at
    datetime finished_at
    datetime expires_at
    string token
    datetime lease_until
    integer tries
    string storage_name UK
    integer size
  }
  roles {
    integer id PK
    string name UK
  }
  rubric_previews {
    integer id PK
    integer assignment_id FK
    integer user_id FK
    jsonb rubric
    string status
    string token
    datetime lease_until
    integer tries
    jsonb results
    datetime created_at
    datetime finished_at
  }
  sections {
    integer id PK
    integer course_id FK
    integer teacher_id FK
    string name
    string term
    string join_code UK
    boolean is_closed
  }
  similarity_details {
    integer id PK
    integer result_id FK
    integer first_file_id FK
    integer first_start
    integer first_end
    integer second_file_id FK
    integer second_start
    integer second_end
    integer tokens
  }
  similarity_results {
    integer id PK
    integer run_id FK
    integer first_id FK
    integer second_id FK
    numeric average
    numeric maximum
    numeric structure
    boolean structure_partial
    boolean is_identical
    boolean is_short
    boolean is_partial
    string level
    jsonb signals
    string review
    text note
    integer reviewed_by FK
    datetime reviewed_at
  }
  similarity_runs {
    integer id PK
    integer assignment_id FK
    string language
    string status
    integer created_by FK
    datetime created_at
    datetime started_at
    datetime finished_at
    string token
    datetime lease_until
    integer tries
    string error
    string tool_version
    integer min_tokens
    string base_sha
    string structure_version
    integer min_nodes
    integer levels_version
    jsonb members
    jsonb clusters
  }
  submission_files {
    integer id PK
    integer submission_id FK
    string path
    string storage_name UK
    integer size
    string sha256
  }
  submissions {
    integer id PK
    integer assignment_id FK
    integer user_id FK
    integer section_id FK
    integer attempt
    string language
    string status
    boolean is_late
    integer late_penalty_percent
    datetime submitted_at
  }
  system_settings {
    string key PK
    jsonb value
    datetime updated_at
    integer updated_by FK
  }
  test_cases {
    integer id PK
    integer assignment_id FK
    integer position
    text input_data
    text expected_output
    boolean is_hidden
    integer weight
    string compare_mode
    double tolerance
  }
  test_results {
    integer id PK
    integer job_id FK
    integer test_case_id FK
    integer position
    boolean is_hidden
    integer weight
    string verdict
    integer time_ms
    integer memory_kb
    text input_data
    text expected_output
    text output
    text error_output
  }
  trial_runs {
    integer id PK
    integer assignment_id FK
    integer user_id FK
    string language
    jsonb files
    datetime created_at
  }
  user_roles {
    integer user_id PK, FK
    integer role_id FK
  }
  users {
    integer id PK
    string email UK
    string password_hash
    string full_name
    string student_code UK
    boolean is_active
    boolean must_change_password
    integer token_version
    datetime created_at
  }
```
