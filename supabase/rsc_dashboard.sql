-- RSC Dashboard : base de donnees des dashs en ligne (Supabase > SQL Editor > coller > Run). A lancer UNE fois.
-- Officiels RSC = envoyes par un compte admin ; Communaute = envoyes par les gens (compte e-mail ou Google), visibles apres validation.

create table if not exists public.rsc_admins (user_id uuid primary key references auth.users on delete cascade);

create or replace function public.rsc_is_admin() returns boolean language sql stable security definer set search_path = public as
$$ select exists (select 1 from public.rsc_admins where user_id = auth.uid()) $$;

create table if not exists public.rsc_dashs (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  author text not null default '',
  name text not null check (char_length(name) between 2 and 80),
  kind text not null default 'rsc' check (kind in ('rsc', 'simhub')),
  games text[] not null default '{}',
  cars text[] not null default '{}',
  cat text not null default '',
  descr text not null default '' check (char_length(descr) <= 500),
  file_path text not null,
  preview_path text,
  photo_path text,
  status text not null default 'pending' check (status in ('pending', 'ok', 'refused')),
  official boolean not null default false,
  downloads integer not null default 0
);
create index if not exists rsc_dashs_status on public.rsc_dashs (status, official, created_at desc);

alter table public.rsc_dashs enable row level security;
alter table public.rsc_admins enable row level security;

drop policy if exists "lire" on public.rsc_dashs;
create policy "lire" on public.rsc_dashs for select using (status = 'ok' or user_id = auth.uid() or public.rsc_is_admin());
drop policy if exists "envoyer" on public.rsc_dashs;
create policy "envoyer" on public.rsc_dashs for insert to authenticated
  with check (user_id = auth.uid() and ((status = 'pending' and official = false) or public.rsc_is_admin()));
drop policy if exists "modifier" on public.rsc_dashs;
create policy "modifier" on public.rsc_dashs for update to authenticated
  using (public.rsc_is_admin() or (user_id = auth.uid() and status = 'pending'))
  with check (public.rsc_is_admin() or (user_id = auth.uid() and status = 'pending' and official = false));
drop policy if exists "supprimer" on public.rsc_dashs;
create policy "supprimer" on public.rsc_dashs for delete to authenticated using (public.rsc_is_admin() or user_id = auth.uid());
drop policy if exists "admins" on public.rsc_admins;
create policy "admins" on public.rsc_admins for select using (user_id = auth.uid());

-- compteur de telechargements (sans compte)
create or replace function public.rsc_download(dash uuid) returns void language sql security definer set search_path = public as
$$ update public.rsc_dashs set downloads = downloads + 1 where id = dash and status = 'ok' $$;
grant execute on function public.rsc_download(uuid) to anon, authenticated;

-- fichiers : dossier = identifiant du compte ; lecture publique
insert into storage.buckets (id, name, public) values ('rsc-dashs', 'rsc-dashs', true) on conflict (id) do nothing;
drop policy if exists "rsc lire" on storage.objects;
create policy "rsc lire" on storage.objects for select using (bucket_id = 'rsc-dashs');
drop policy if exists "rsc envoyer" on storage.objects;
create policy "rsc envoyer" on storage.objects for insert to authenticated
  with check (bucket_id = 'rsc-dashs' and (storage.foldername(name))[1] = auth.uid()::text);
drop policy if exists "rsc supprimer" on storage.objects;
create policy "rsc supprimer" on storage.objects for delete to authenticated
  using (bucket_id = 'rsc-dashs' and ((storage.foldername(name))[1] = auth.uid()::text or public.rsc_is_admin()));

-- Te mettre admin (apres t'etre connecte une fois sur le site) : remplace l'e-mail puis Run
-- insert into public.rsc_admins (user_id) select id from auth.users where email = 'TON_EMAIL@exemple.fr';

-- ---------------------------------------------------------------------------------------------
-- Ajout d12/2026 : « Mes PC » — le PC (connecte a ton compte) note son adresse sur le Wi-Fi,
-- le telephone (connecte au meme compte) la retrouve tout seul au premier lancement.
create table if not exists public.rsc_pcs (
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  pc_id text not null,
  name text,
  url text,
  updated_at timestamptz not null default now(),
  primary key (user_id, pc_id));
alter table public.rsc_pcs enable row level security;
drop policy if exists "mes pc" on public.rsc_pcs;
create policy "mes pc" on public.rsc_pcs for all using (user_id = auth.uid()) with check (user_id = auth.uid());
