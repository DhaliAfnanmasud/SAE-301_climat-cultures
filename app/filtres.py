def nombre_fr(valeur):
    return f"{float(valeur):,.1f}".replace(",", "\u202f").replace(".", ",")