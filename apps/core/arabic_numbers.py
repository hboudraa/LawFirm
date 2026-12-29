"""تفقيط المبالغ بالعربية (دينار جزائري وسنتيم). مخصص للإيصالات ويُراجَع لغوياً عند الحاجة."""
from decimal import ROUND_HALF_UP, Decimal

ONES = ["", "واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة", "عشرة"]
TEENS = {11: "أحد عشر", 12: "اثنا عشر", 13: "ثلاثة عشر", 14: "أربعة عشر", 15: "خمسة عشر",
         16: "ستة عشر", 17: "سبعة عشر", 18: "ثمانية عشر", 19: "تسعة عشر"}
TENS = {20: "عشرون", 30: "ثلاثون", 40: "أربعون", 50: "خمسون", 60: "ستون", 70: "سبعون", 80: "ثمانون", 90: "تسعون"}
HUNDREDS = {1: "مئة", 2: "مئتان", 3: "ثلاثمئة", 4: "أربعمئة", 5: "خمسمئة", 6: "ستمئة",
            7: "سبعمئة", 8: "ثمانمئة", 9: "تسعمئة"}
# (المفرد، المثنى، الجمع) لكل مرتبة
SCALES = [(None, None, None), ("ألف", "ألفان", "آلاف"), ("مليون", "مليونان", "ملايين"),
          ("مليار", "ملياران", "مليارات")]


def _below_100(n):
    if n == 0:
        return ""
    if n <= 10:
        return ONES[n]
    if n in TEENS:
        return TEENS[n]
    tens, unit = (n // 10) * 10, n % 10
    return TENS[tens] if unit == 0 else f"{ONES[unit]} و{TENS[tens]}"


def _below_1000(n):
    h, rest = divmod(n, 100)
    parts = []
    if h:
        parts.append(HUNDREDS[h])
    if rest:
        parts.append(_below_100(rest))
    return " و".join(parts)


def integer_to_words(n):
    if n == 0:
        return "صفر"
    groups, i = [], 0
    while n:
        n, g = divmod(n, 1000)
        groups.append(g)
        i += 1
    if len(groups) > len(SCALES):
        raise ValueError("المبلغ أكبر من المدى المدعوم.")
    parts = []
    for idx in range(len(groups) - 1, -1, -1):
        g = groups[idx]
        if not g:
            continue
        if idx == 0:
            parts.append(_below_1000(g))
            continue
        single, dual, plural = SCALES[idx]
        if g == 1:
            parts.append(single)
        elif g == 2:
            parts.append(dual)
        elif 3 <= g <= 10:
            parts.append(f"{ONES[g]} {plural}")
        else:
            parts.append(f"{_below_1000(g)} {single}")
    return " و".join(parts)


def _counted(n, forms):
    """يختار صيغة المعدود (دينار/سنتيم) حسب العدد. forms = (مفرد، مثنى، جمع، تمييز منصوب)."""
    single, dual, plural, accusative = forms
    r = n % 100
    if n == 1:
        return f"{single} واحد"
    if n == 2:
        return dual
    if 3 <= r <= 10:
        return plural
    if 11 <= r <= 99:
        return accusative
    return single


DINAR = {"base": ("دينار", "ديناران", "دنانير", "ديناراً"),
         "adj": ("جزائري", "جزائريان", "جزائرية", "جزائرياً")}
SANTIM = ("سنتيم", "سنتيمان", "سنتيمات", "سنتيماً")


def _dinar_phrase(n):
    r = n % 100
    noun = _counted(n, DINAR["base"])
    if n == 2:
        adj = DINAR["adj"][1]
    elif 3 <= r <= 10:
        adj = DINAR["adj"][2]
    elif 11 <= r <= 99:
        adj = DINAR["adj"][3]
    else:
        adj = DINAR["adj"][0]
    if n == 1:
        return "دينار جزائري واحد"
    return f"{noun} {adj}"


def amount_to_arabic_words(amount):
    """1250.50 -> «ألف ومئتان وخمسون ديناراً جزائرياً وخمسون سنتيماً»."""
    amount = Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount < 0:
        raise ValueError("المبلغ لا يكون سالباً.")
    dinars = int(amount)
    centimes = int((amount - dinars) * 100)
    parts = []
    if dinars:
        words = integer_to_words(dinars)
        if dinars == 1:
            parts.append(_dinar_phrase(1))
        elif dinars == 2:
            parts.append(_dinar_phrase(2))
        else:
            parts.append(f"{words} {_dinar_phrase(dinars)}")
    if centimes:
        if centimes == 1:
            parts.append("سنتيم واحد")
        elif centimes == 2:
            parts.append("سنتيمان")
        else:
            parts.append(f"{integer_to_words(centimes)} {_counted(centimes, SANTIM)}")
    return " و".join(parts) if parts else "صفر دينار جزائري"
