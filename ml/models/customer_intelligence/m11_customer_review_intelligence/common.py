import re, unicodedata

def clean_text(value):
    if value is None:
        return ""
    text = unicodedata.normalize("NFKC", str(value))
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def as_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().upper() in {"TRUE","1","YES","Y"}
