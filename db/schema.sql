-- Schema cho data/agent.db — bộ nhớ dùng chung của mọi agent.
-- Idempotent: mọi lệnh CREATE đều có IF NOT EXISTS.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS projects (
  id          TEXT PRIMARY KEY,                 -- slug, vd: launch-video-2026
  name        TEXT NOT NULL,
  path        TEXT NOT NULL UNIQUE,             -- projects/<slug>
  status      TEXT NOT NULL DEFAULT 'active',   -- active|paused|done|archived
  brief       TEXT,
  created_at  TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS assets (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id  TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  rel_path    TEXT NOT NULL,                    -- tương đối với repo root
  kind        TEXT NOT NULL,                    -- video|audio|image|subtitle|document|other
  role        TEXT,                             -- input|reference|derived|final
  sha256      TEXT,
  duration    REAL,
  width       INTEGER,
  height      INTEGER,
  notes       TEXT,
  created_at  TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (project_id, rel_path)
);

CREATE TABLE IF NOT EXISTS rules (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  scope       TEXT NOT NULL,                    -- global|project
  project_id  TEXT REFERENCES projects(id) ON DELETE CASCADE,
  rule        TEXT NOT NULL,
  why         TEXT,
  source      TEXT,                             -- user|manual|experience:<id>
  confidence  REAL NOT NULL DEFAULT 0.6,
  enabled     INTEGER NOT NULL DEFAULT 1,
  hits        INTEGER NOT NULL DEFAULT 0,
  created_at  TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at  TEXT NOT NULL DEFAULT (datetime('now')),
  CHECK ((scope = 'global' AND project_id IS NULL)
      OR (scope = 'project' AND project_id IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS experiences (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id        TEXT REFERENCES projects(id) ON DELETE SET NULL,
  task_type         TEXT NOT NULL,              -- trim|caption|reframe|thumbnail|grading|...
  situation         TEXT NOT NULL,              -- user muốn gì / ngữ cảnh
  action            TEXT NOT NULL,              -- agent đã làm gì
  outcome           TEXT NOT NULL CHECK (outcome IN ('success','failure','partial')),
  signal            TEXT,                       -- bằng chứng: lời user, QC fail, file được giữ...
  lesson            TEXT NOT NULL,              -- kết luận cụ thể, dùng được lại
  evidence          TEXT,                       -- JSON array of paths
  confidence        REAL NOT NULL DEFAULT 0.5,
  severity          INTEGER NOT NULL DEFAULT 1, -- 1..5, mức độ tệ nếu lặp lại
  times_applied     INTEGER NOT NULL DEFAULT 0,
  last_applied_at   TEXT,
  created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS preferences (
  id                    INTEGER PRIMARY KEY AUTOINCREMENT,
  key                   TEXT NOT NULL UNIQUE,   -- caption_style|language|loudness_target|...
  value                 TEXT NOT NULL,
  context               TEXT NOT NULL DEFAULT 'global', -- 'global' hoặc project slug
  confidence            REAL NOT NULL DEFAULT 0.5,
  source_experience_id  INTEGER REFERENCES experiences(id) ON DELETE SET NULL,
  updated_at            TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS runs (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id    TEXT REFERENCES projects(id) ON DELETE SET NULL,
  request       TEXT NOT NULL,
  status        TEXT NOT NULL DEFAULT 'running'
                CHECK (status IN ('running','done','failed','partial')),
  plan_json     TEXT,
  final_path    TEXT,
  receipt_path  TEXT,
  started_at    TEXT NOT NULL DEFAULT (datetime('now')),
  ended_at      TEXT
);

CREATE TABLE IF NOT EXISTS run_events (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id      INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  ts          TEXT NOT NULL DEFAULT (datetime('now')),
  level       TEXT NOT NULL,                    -- info|warn|error
  tool        TEXT,
  args_json   TEXT,
  result_json TEXT,
  message     TEXT
);

CREATE TABLE IF NOT EXISTS quality_checks (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id      INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  check_name  TEXT NOT NULL,                    -- black_frame|silence|loudness|duration|aspect|visual_review
  passed      INTEGER NOT NULL,
  detail      TEXT,
  checked_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_exp_task     ON experiences(task_type, confidence DESC);
CREATE INDEX IF NOT EXISTS idx_exp_project  ON experiences(project_id);
CREATE INDEX IF NOT EXISTS idx_rules_scope  ON rules(scope, project_id);
CREATE INDEX IF NOT EXISTS idx_runs_project  ON runs(project_id, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_assets_proj   ON assets(project_id, role);
