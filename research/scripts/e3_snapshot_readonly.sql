BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '15s';
SELECT current_setting('server_version') AS pg_version,
       current_setting('transaction_read_only') AS read_only;
SELECT extname, extversion FROM pg_extension WHERE extname IN ('vector', 'pg_trgm') ORDER BY 1;
SELECT count(*) AS chunks, count(embedding) AS embedded, count(content_tsv) AS indexed_content,
       count(province_new_id) AS scoped, min(vector_dims(embedding)) AS min_dimension,
       max(vector_dims(embedding)) AS max_dimension
FROM document_chunks;
SELECT COALESCE(embedding_model, '(null)') AS embedding_model, count(*) AS chunks
FROM document_chunks GROUP BY 1 ORDER BY 1;
SELECT COALESCE(p.code, '(unscoped)') AS province_code, count(*) AS chunks, count(c.embedding) AS embedded
FROM document_chunks c LEFT JOIN provinces_new p ON p.id = c.province_new_id GROUP BY 1 ORDER BY 1;
SELECT count(*) AS units_without_normalized_name FROM (
    SELECT name_norm FROM admin_units_old UNION ALL SELECT name_norm FROM admin_units_new
) AS units WHERE nullif(name_norm, '') IS NULL;
SELECT count(*) AS mappings, count(article_no) AS article_refs FROM unit_mapping;
SELECT 'chunks' AS component, encode(sha256(convert_to(COALESCE(string_agg(
    encode(sha256(convert_to(jsonb_build_array(c.id,c.document_id,c.chunk_index,c.province_new_id,
        c.section_label,c.content,c.content_tsv,c.embedding_model,c.embedding::text)::text,'UTF8')),'hex'),
    '' ORDER BY c.id),''),'UTF8')),'hex') AS sha256 FROM document_chunks c
UNION ALL
SELECT 'legal_documents', encode(sha256(convert_to(COALESCE(string_agg(
    encode(sha256(convert_to(to_jsonb(d)::text,'UTF8')),'hex'), '' ORDER BY d.id),''),'UTF8')),'hex')
FROM legal_documents d
UNION ALL
SELECT 'structured_lookup', encode(sha256(convert_to(COALESCE(string_agg(
    encode(sha256(convert_to(payload,'UTF8')),'hex'), '' ORDER BY kind,id),''),'UTF8')),'hex')
FROM (
    SELECT 'old' AS kind, id, to_jsonb(u)::text AS payload FROM admin_units_old u
    UNION ALL SELECT 'new', id, to_jsonb(u)::text FROM admin_units_new u
    UNION ALL SELECT 'mapping', id, to_jsonb(u)::text FROM unit_mapping u
    UNION ALL SELECT 'pold', id, to_jsonb(u)::text FROM provinces_old u
    UNION ALL SELECT 'pnew', id, to_jsonb(u)::text FROM provinces_new u
    UNION ALL SELECT 'pmap', id, to_jsonb(u)::text FROM province_mapping u
) AS lookup;
ROLLBACK;
