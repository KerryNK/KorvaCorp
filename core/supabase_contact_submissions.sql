-- Run once in the Supabase SQL Editor for the project used by this site.
-- Public visitors can submit inquiries but cannot read or modify submissions.
create table if not exists public.contact_submissions (
    id bigint generated always as identity primary key,
    full_name text not null check (char_length(btrim(full_name)) between 1 and 150),
    organization text not null default '' check (char_length(organization) <= 200),
    email text not null check (char_length(email) <= 254 and email like '%@%'),
    inquiry_type text not null check (
        inquiry_type in (
            'strategic_partnership',
            'capital_alignment',
            'media_public_relations',
            'operational_collaboration'
        )
    ),
    message text not null check (char_length(btrim(message)) between 1 and 10000),
    submitted_at timestamptz not null default now()
);

alter table public.contact_submissions enable row level security;
grant insert on table public.contact_submissions to anon;

drop policy if exists "Allow validated public contact submissions" on public.contact_submissions;
create policy "Allow validated public contact submissions"
    on public.contact_submissions
    for insert
    to anon
    with check (
        char_length(btrim(full_name)) between 1 and 150
        and char_length(organization) <= 200
        and char_length(email) <= 254
        and email like '%@%'
        and inquiry_type in (
            'strategic_partnership',
            'capital_alignment',
            'media_public_relations',
            'operational_collaboration'
        )
        and char_length(btrim(message)) between 1 and 10000
    );
