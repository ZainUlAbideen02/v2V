from v2v.mt import Translator


def test_real_translation_and_bypass():
    model = Translator()
    try:
        s = "The weather is warm."
        assert model(s,"en","en")==s
        assert model(s,"en","vi") not in ("",s)
        assert model(s,"en","ur","vi")
    finally:
        model.close()
