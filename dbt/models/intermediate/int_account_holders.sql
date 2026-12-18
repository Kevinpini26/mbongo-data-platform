-- Un compte = un titulaire. On récupère aussi la meilleure carte liée au compte
-- et le nombre de mandataires, pour enrichir la dimension compte.
with dispositions as (
    select * from {{ ref('stg_dispositions') }}
),

owners as (
    select account_id, client_id as owner_client_id
    from dispositions
    where role = 'titulaire'
    qualify row_number() over (partition by account_id order by disp_id) = 1
),

proxies as (
    select account_id, count(*) as nb_proxies
    from dispositions
    where role = 'mandataire'
    group by account_id
),

cards as (
    -- meilleure carte du compte : gold > classic > junior
    select
        d.account_id,
        case min(case c.card_type when 'gold' then 1 when 'classic' then 2 else 3 end)
            when 1 then 'gold'
            when 2 then 'classic'
            else 'junior'
        end as best_card_type
    from {{ ref('stg_cards') }} c
    join dispositions d using (disp_id)
    group by d.account_id
)

select
    o.account_id,
    o.owner_client_id,
    coalesce(p.nb_proxies, 0)            as nb_proxies,
    coalesce(c.best_card_type, 'aucune') as card_type
from owners o
left join proxies p using (account_id)
left join cards c using (account_id)
