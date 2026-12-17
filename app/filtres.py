def nombre_fr(valeur, decimales=1):
    return f"{float(valeur):,.{decimales}f}".replace(",", "\u202f").replace(".", ",")