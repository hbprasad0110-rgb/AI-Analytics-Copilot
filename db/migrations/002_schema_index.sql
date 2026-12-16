CREATE TABLE IF NOT EXISTS data_source_schema_index (
  data_source_id UUID PRIMARY KEY REFERENCES data_sources(id) ON DELETE CASCADE,
  index_data JSONB NOT NULL,
  indexed_at TIMESTAMP NOT NULL DEFAULT NOW()
);
