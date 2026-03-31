{{
  config(
    materialized = 'incremental'
    )
}}

SELECT * FROM {{ source('raw', 'raw_internships') }}
{% if is_incremental() %}
WHERE loaded_at > (SELECT COALESCE(MAX(loaded_at), '1900-01-01'::date) FROM {{ this }})
{% endif %}
