-- Labor V5.1: permit the version-bound XLSX beside its PDF in the private bucket.
-- No public-access, ownership, size-limit, calculation or version-schema change.
update storage.buckets
set allowed_mime_types = case when allowed_mime_types is null then null else
    array(select distinct value from unnest(allowed_mime_types ||
        array['application/vnd.openxmlformats-officedocument.spreadsheetml.sheet']) value)
    end
where id = 'project-proposals';
