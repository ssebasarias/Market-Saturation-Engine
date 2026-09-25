from saturation_engine.services import concept_taxonomy as tx


def test_domain_list_is_fixed_and_spanish():
    codes = tx.DOMINIO_CODES
    assert len(codes) == len(set(codes))
    assert 20 <= len(codes) <= 30
    for required in (
        "salud_bienestar", "juguetes_juegos", "mascotas", "ropa_calzado",
        "bolsos_accesorios_moda", "no_producto", "belleza_cuidado_personal",
    ):
        assert required in codes
    # The fallback is a storage value only; the LLM can never pick it.
    assert tx.DOMINIO_FALLBACK == "no_clasificado"
    assert tx.DOMINIO_FALLBACK not in codes
    assert tx.DOMINIO_FALLBACK in dict(tx.DOMINIO_CHOICES)


def test_coerce_dominio_exact_and_aliases():
    assert tx.coerce_dominio("salud_bienestar") == "salud_bienestar"
    assert tx.coerce_dominio(" Salud y Bienestar ") == "salud_bienestar"
    assert tx.coerce_dominio("juguetes") == "juguetes_juegos"
    assert tx.coerce_dominio("MASCOTAS") == "mascotas"
    assert tx.coerce_dominio("no_es_producto") == "no_producto"


def test_coerce_dominio_never_invents():
    assert tx.coerce_dominio("astronomia") == "no_clasificado"
    assert tx.coerce_dominio("") == "no_clasificado"
    assert tx.coerce_dominio(None) == "no_clasificado"


def test_coerce_usuario():
    assert tx.coerce_usuario("niños") == "ninos"
    assert tx.coerce_usuario("Mujeres") == "mujeres"
    assert tx.coerce_usuario("perros") == "mascotas"
    assert tx.coerce_usuario("marcianos") == "general"
    assert tx.coerce_usuario(None) == "general"


def test_dominio_prompt_lines_mention_every_code():
    text = tx.dominio_prompt_lines()
    for code in tx.DOMINIO_CODES:
        assert code in text
