create index if not exists policy_chunks_content_english_fts_idx
on public.policy_chunks using gin (to_tsvector('english', content));

create or replace function public.search_policy_chunks_full_text(
  query_text text,
  target_workspace_id uuid,
  match_count integer default 12
)
returns table (
  id uuid,
  policy_id uuid,
  workspace_id uuid,
  chunk_index integer,
  content text,
  metadata jsonb,
  created_at timestamptz,
  similarity double precision,
  policy_title text,
  policy_source_url text
)
language sql
security definer
set search_path = public
stable
as $$
  with query_terms as (
    select
      websearch_to_tsquery('english', query_text) as strict_query,
      to_tsquery(
        'english',
        coalesce(
          nullif(
            array_to_string(
              tsvector_to_array(to_tsvector('english', query_text)),
              ' | '
            ),
            ''
          ),
          'flowpilot_nomatch'
        )
      ) as fallback_query
  )
  select
    pc.id,
    pc.policy_id,
    pc.workspace_id,
    pc.chunk_index,
    pc.content,
    pc.metadata,
    pc.created_at,
    null::double precision as similarity,
    p.title as policy_title,
    p.source_url as policy_source_url
  from public.policy_chunks pc
  join public.policies p on p.id = pc.policy_id
  cross join query_terms q
  where pc.workspace_id = target_workspace_id
    and public.has_workspace_role(target_workspace_id, array['reviewer','admin']::public.user_role[])
    and (
      to_tsvector('english', pc.content) @@ q.strict_query
      or to_tsvector('english', pc.content) @@ q.fallback_query
    )
  order by case
      when to_tsvector('english', pc.content) @@ q.strict_query
        then ts_rank_cd(to_tsvector('english', pc.content), q.strict_query)
      else ts_rank_cd(to_tsvector('english', pc.content), q.fallback_query)
    end desc,
    pc.id
  limit greatest(least(match_count, 100), 1);
$$;

revoke all on function public.search_policy_chunks_full_text(text, uuid, integer) from public;
grant execute on function public.search_policy_chunks_full_text(text, uuid, integer) to authenticated;
