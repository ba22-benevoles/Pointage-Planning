-- Gestion des postes depuis l'admin (onglet Paramètres)
--   - case « Au planning » par poste (colonne dans_planning, oui par défaut)
--   - ajout d'un poste sans id à donner à la main (numérotation automatique)
--   - suppression d'un poste uniquement s'il n'a jamais servi (fonction supprimer_poste)
-- À exécuter dans le SQL Editor de CHAQUE projet (Saint-Brieuc d'abord, puis Lannion).
-- Sans effet visible tant qu'on ne touche à rien : tous les postes restent « au planning ».

-- 1. Case « Au planning »
alter table public.postes add column if not exists dans_planning boolean not null default true;

-- 2. Numérotation automatique de postes.id
create sequence if not exists public.postes_id_seq owned by public.postes.id;
select setval('public.postes_id_seq', coalesce((select max(id) from public.postes), 0) + 1, false);
alter table public.postes alter column id set default nextval('public.postes_id_seq');

-- 3. Droits : les admins peuvent créer des postes (la modification était déjà permise)
grant select on public.postes to anon, authenticated;
grant insert, update on public.postes to authenticated;
grant usage, select on sequence public.postes_id_seq to authenticated;

drop policy if exists postes_insert_admin on public.postes;
create policy postes_insert_admin on public.postes
  for insert to authenticated
  with check (exists (select 1 from public.admins a where a.user_id = auth.uid()));

-- 4. Suppression contrôlée : refusée si le poste a des qualifications ou des affectations
create or replace function public.supprimer_poste(p_id integer)
returns text
language plpgsql
security definer
set search_path = public
as $$
declare
  v_nom text;
  n_qualifies int;
  n_plannings int;
begin
  if not exists (select 1 from admins where user_id = auth.uid()) then
    raise exception 'Accès réservé aux administrateurs';
  end if;
  select nom into v_nom from postes where id = p_id;
  if v_nom is null then
    raise exception 'Poste introuvable';
  end if;
  select count(*) into n_qualifies from benevole_postes where poste_id = p_id;
  select count(*) into n_plannings from planning where poste_id = p_id;
  if n_qualifies > 0 or n_plannings > 0 then
    raise exception 'Le poste « % » est utilisé (% fiche(s) qualifiée(s), % affectation(s) au planning). Décoche plutôt « Au planning ».',
      v_nom, n_qualifies, n_plannings;
  end if;
  delete from postes where id = p_id;
  return v_nom;
end;
$$;
revoke all on function public.supprimer_poste(integer) from public, anon;
grant execute on function public.supprimer_poste(integer) to authenticated;

-- 5. Vérification
select id, nom, effectif_min, effectif_max, dans_planning from public.postes order by id;
