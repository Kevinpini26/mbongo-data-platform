{# Les codes de la banque sont en tchèque. On les remplace par des libellés français. #}

{% macro operation_label(column) -%}
    case upper(trim({{ column }}))
        when 'VYBER KARTOU' then 'retrait_carte'
        when 'VKLAD' then 'depot_especes'
        when 'PREVOD Z UCTU' then 'virement_recu'
        when 'VYBER' then 'retrait_especes'
        when 'PREVOD NA UCET' then 'virement_emis'
        else 'operation_interne'
    end
{%- endmacro %}

{% macro k_symbol_label(column) -%}
    case upper(trim({{ column }}))
        when 'POJISTNE' then 'assurance'
        when 'SLUZBY' then 'frais_releve'
        when 'UROK' then 'interets'
        when 'SANKC. UROK' then 'penalite_solde_negatif'
        when 'SIPO' then 'charges_menage'
        when 'DUCHOD' then 'pension'
        when 'UVER' then 'remboursement_pret'
        when 'LEASING' then 'leasing'
        else 'non_precise'
    end
{%- endmacro %}

{% macro frequency_label(column) -%}
    case upper(trim({{ column }}))
        when 'POPLATEK MESICNE' then 'mensuel'
        when 'POPLATEK TYDNE' then 'hebdomadaire'
        when 'POPLATEK PO OBRATU' then 'apres_transaction'
        else 'inconnu'
    end
{%- endmacro %}
