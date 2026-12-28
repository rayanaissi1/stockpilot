{# Utilise "staging" et "mart" tels quels, sans prefixe dbo_ #}
{% macro generate_schema_name(custom_schema_name, node) -%}
  {{ (custom_schema_name or target.schema) | trim }}
{%- endmacro %}
