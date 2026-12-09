-- Bilans : un bénévole sans pointage dans l'année ne doit pas recevoir 3 h fantômes.
-- Le left join produit une ligne aux heures NULL ; seule une vraie session
-- (arrivée renseignée, départ manquant) garde le forfait de 3 h.
create or replace function public.duree_pointage(p_heure_arrivee time without time zone, p_heure_depart time without time zone)
returns interval
language plpgsql immutable
as $$
begin
  if p_heure_arrivee is null then
    return interval '0';
  end if;
  if p_heure_depart is null then
    return interval '180 minutes';
  end if;
  return p_heure_depart - p_heure_arrivee;
end;
$$;
