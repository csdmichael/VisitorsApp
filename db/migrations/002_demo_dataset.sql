ALTER TABLE dbo.sites ADD demo_dataset varchar(80) NULL;
GO
CREATE INDEX ix_sites_demo_dataset ON dbo.sites(demo_dataset);
CREATE UNIQUE INDEX ux_sites_demo_name ON dbo.sites(demo_dataset, name) WHERE demo_dataset IS NOT NULL;
UPDATE dbo.schema_version SET version = 2;
