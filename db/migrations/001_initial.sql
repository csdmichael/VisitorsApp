CREATE TABLE dbo.staff (
    id int IDENTITY PRIMARY KEY,
    name nvarchar(200) NOT NULL,
    email nvarchar(254) NOT NULL UNIQUE,
    role varchar(20) NOT NULL CHECK (role IN ('admin','manager')),
    is_active bit NOT NULL DEFAULT 1
);
CREATE TABLE dbo.sites (
    id int IDENTITY PRIMARY KEY,
    name nvarchar(200) NOT NULL,
    state nvarchar(100) NOT NULL DEFAULT '',
    zip nvarchar(20) NOT NULL DEFAULT '',
    city nvarchar(100) NOT NULL DEFAULT '',
    address nvarchar(400) NOT NULL DEFAULT '',
    time_zone varchar(100) NOT NULL DEFAULT 'America/Los_Angeles',
    is_active bit NOT NULL DEFAULT 1
);
CREATE TABLE dbo.sites_managers (
    site_id int NOT NULL REFERENCES dbo.sites(id),
    manager_id int NOT NULL REFERENCES dbo.staff(id),
    PRIMARY KEY (site_id, manager_id)
);
CREATE TABLE dbo.site_schedule (
    id int IDENTITY PRIMARY KEY,
    site_id int NOT NULL REFERENCES dbo.sites(id),
    day_of_week int NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    start_at time NOT NULL,
    end_at time NOT NULL,
    UNIQUE (site_id, day_of_week),
    CHECK (end_at > start_at)
);
CREATE TABLE dbo.events (
    id int IDENTITY PRIMARY KEY,
    site_id int NOT NULL UNIQUE REFERENCES dbo.sites(id),
    name nvarchar(200) NOT NULL
);
CREATE TABLE dbo.registered_visitors (
    id int IDENTITY PRIMARY KEY,
    event_id int NOT NULL REFERENCES dbo.events(id),
    name nvarchar(200) NOT NULL,
    email nvarchar(254) NULL,
    is_active bit NOT NULL DEFAULT 1
);
CREATE INDEX ix_registered_visitors_event_id ON dbo.registered_visitors(event_id);
CREATE TABLE dbo.checkin_sessions (
    id int IDENTITY PRIMARY KEY,
    site_id int NOT NULL REFERENCES dbo.sites(id),
    day date NOT NULL,
    token varchar(100) NOT NULL UNIQUE,
    active bit NOT NULL DEFAULT 1,
    UNIQUE (site_id, day)
);
CREATE TABLE dbo.visits (
    id int IDENTITY PRIMARY KEY,
    timestamp datetime2 NOT NULL,
    visitor_id int NOT NULL REFERENCES dbo.registered_visitors(id),
    session_id int NOT NULL REFERENCES dbo.checkin_sessions(id),
    UNIQUE (visitor_id, session_id)
);
CREATE INDEX ix_visits_timestamp ON dbo.visits(timestamp);
CREATE INDEX ix_visits_session_id ON dbo.visits(session_id);
CREATE TABLE dbo.otp_codes (
    email nvarchar(254) NOT NULL PRIMARY KEY,
    digest varchar(128) NOT NULL,
    salt varchar(100) NOT NULL,
    expires_at datetime2 NOT NULL,
    created_at datetime2 NOT NULL,
    attempts int NOT NULL DEFAULT 0,
    used bit NOT NULL DEFAULT 0
);
CREATE TABLE dbo.login_sessions (
    digest varchar(64) NOT NULL PRIMARY KEY,
    staff_id int NOT NULL REFERENCES dbo.staff(id),
    expires_at datetime2 NOT NULL
);
CREATE INDEX ix_login_sessions_expires_at ON dbo.login_sessions(expires_at);
CREATE TABLE dbo.schema_version (version int NOT NULL PRIMARY KEY);
INSERT dbo.schema_version(version) VALUES (1);
INSERT dbo.staff(name, email, role, is_active)
VALUES (N'Michael Yaacoub', 'myaacoub@microsoft.com', 'admin', 1);
GO
CREATE VIEW dbo.system_admins AS
SELECT id, name, email, is_active FROM dbo.staff WHERE role = 'admin';
GO
CREATE VIEW dbo.site_managers AS
SELECT id, name, email, is_active FROM dbo.staff WHERE role = 'manager';
