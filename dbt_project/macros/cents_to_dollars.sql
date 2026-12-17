{% macro cents_to_dollars(column_name, scale=2) -%}
    ROUND(CAST({{ column_name }} AS DOUBLE) / 100.0, {{ scale }})
{%- endmacro %}
