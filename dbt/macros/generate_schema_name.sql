{#
  Par défaut dbt colle le dataset du profil devant le schéma personnalisé
  (mbongo_staging_mbongo_marts). On veut le nom exact créé par Terraform.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
