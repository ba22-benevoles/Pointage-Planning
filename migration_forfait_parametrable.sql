-- Durée forfaitaire d'une session non clôturée : paramètre par site (table parametres)
-- À exécuter dans le SQL Editor de CHAQUE projet (Lannion, Saint-Brieuc…).
-- Valeur par défaut : 180 minutes (3 h), comportement inchangé tant qu'on ne la modifie pas.

-- 1. Table des paramètres du site
create table if not exists public.parametres (
  cle    text primary key,
  valeur text not null
);
alter table public.parametres enable row level security;

-- Lecture : le kiosque (non connecté) en a besoin pour la régularisation
drop policy if exists parametres_lecture on public.parametres;
create policy parametres_lecture on public.parametres
  for select to anon, authenticated using (true);

-- Écriture : administrateurs uniquement
drop policy if exists parametres_ecriture_admin on public.parametres;
create policy parametres_ecriture_admin on public.parametres
  for all to authenticated
  using (exists (select 1 from public.admins a where a.user_id = auth.uid()))
  with check (exists (select 1 from public.admins a where a.user_id = auth.uid()));

insert into public.parametres (cle, valeur) values ('forfait_session_minutes', '180')
on conflict (cle) do nothing;

-- 2. duree_pointage lit désormais la durée forfaitaire dans parametres
--    (STABLE au lieu de IMMUTABLE, puisqu'elle lit une table)
create or replace function public.duree_pointage(p_heure_arrivee time without time zone, p_heure_depart time without time zone)
returns interval
language plpgsql stable
set search_path = public
as $$
begin
  if p_heure_arrivee is null then
    return interval '0';                      -- pas de pointage (ligne vide d'un left join)
  end if;
  if p_heure_depart is null then              -- session non clôturée : forfait du site
    return coalesce((select valeur::int from public.parametres where cle = 'forfait_session_minutes'), 180)
           * interval '1 minute';
  end if;
  return p_heure_depart - p_heure_arrivee;
end;
$$;

-- 3. Vérification
select cle, valeur from public.parametres;

-- Pour Saint-Brieuc (3 h 30) :
-- update public.parametres set valeur = '210' where cle = 'forfait_session_minutes';
