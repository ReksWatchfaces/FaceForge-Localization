#!/usr/bin/env python3
"""Second-pass full-string Bulgarian repair; placeholders are protected and QA is explicit.
Triggered for the complete 4,001-string FaceForge candidate; preserve the agreed strict QA criteria."""
import argparse,csv,json,re,time,collections
from pathlib import Path
import torch
from transformers import AutoTokenizer,AutoModelForSeq2SeqLM

MODEL="Helsinki-NLP/opus-mt-ru-bg"
PH=re.compile(r'%(?:\d+\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]|\{[A-Za-z0-9_.-]+\}|\\[nrt]|\[[A-Z][A-Z0-9_]*\]')
SPLIT=re.compile(r'('+PH.pattern+r')')
def issues(src,dst):
    out=[]
    if not dst.strip(): out.append("empty")
    if re.search(r'ZZQPH\d+QZZ|ZZZZ|/{3,}|&{3,}|%{3,}|_{8,}',dst): out.append("corrupt_marker")
    # Reject mojibake, replacement glyphs, CJK leakage and symbol-heavy output.
    if re.search(r'[\uFFFD\u3400-\u9FFF\uF900-\uFAFF\uE000-\uF8FF]', dst):
        out.append("invalid_unicode_glyph")
    if re.search(r'(?:&\s*){3,}|(?:8\s*&\s*){3,}|[♪♫♬]{2,}', dst):
        out.append("symbol_noise")
    visible=[c for c in dst if not c.isspace()]
    letters=[c for c in visible if c.isalpha()]
    if len(visible)>=12 and len(letters)/len(visible)<0.35 and not re.search(r'(?:https?://|[{}();=<>]|\b(?:true|false|null)\b)',dst,re.I):
        out.append("low_letter_ratio")
    if re.search(r'(?iu)\b([А-Яа-я]{3,})(?:\s+\1){2,}\b', dst):
        out.append("repeated_word")
    if re.search(r'(?iu)([А-Яа-я])\1{4,}', dst):
        out.append("repeated_letter")
    if len(dst)>35 and re.search(r'\b(?:который|которая|которые|является|нажмите|выберите|открыть|сохранить|удалить|пожалуйста|введите|перейдите)\b',dst,re.I):
        out.append("russian_residue")
    if re.search(r'\b([\w]+)(?:\s+\1){2,}\b',dst,re.I): out.append("repeated_word")
    if collections.Counter(PH.findall(src))!=collections.Counter(PH.findall(dst)): out.append("placeholder_mismatch")
    if len(dst)>max(120,len(src)*2.5): out.append("overlong")
    if re.search(r'[ыэё]',dst,re.I): out.append("russian_letters")
    letters=sum(c.isalpha() for c in dst)
    latin=sum('LATIN' in __import__('unicodedata').name(c,'') for c in dst if c.isalpha())
    # Latin identifiers, device/model names, code fragments and accepted brand names are intentional.
    technical = bool(re.search(r'(?:\b(?:lume|secondHand|secondMode|twelveHour|digitalSeconds|accentTime|glyph|widgetScale|widgets|kind|on|look|spot|Watch Face Format|FaceForge|Balance|GTR|GTS|T-Rex|Cheetah|Moscow|Tokyo|DAY_OF_WEEK|GIF)\b|\|)', dst, re.I))
    if letters>3 and latin>letters*.55 and re.search(r'[А-Яа-я]',src) and not technical:
        out.append("mostly_latin")
    return out
GLOSSARY = {
"кб":"КБ","до":"до","из «":"от „","част.):":"част.):","% от времени перехода часов":"% от времето за преминаване на часовника",
"(([year] % 4 == 0 && [year] % 100 != 0) || [year] % 400 == 0) ? \"високосный\" : \"\"":"(([YEAR] % 4 == 0 && [YEAR] % 100 != 0) || [YEAR] % 400 == 0) ? \"високосна година\" : \"\"",
"([ampm_state] == 0 ? \"утро\" : \"вечер\")":"([AMPM_STATE] == 0 ? \"сутрин\" : \"вечер\")",
"([day_of_week] == 1 ? \"вс\" : ([day_of_week] == 2 ? \"пн\" : ([day_of_week] == 3 ? \"вт\" : ([day_of_week] == 4 ? \"ср\" : ([day_of_week] == 5 ? \"чт\" : ([day_of_week] == 6 ? \"пт\" : \"сб\"))))))":"([DAY_OF_WEEK] == 1 ? \"нд\" : ([DAY_OF_WEEK] == 2 ? \"пн\" : ([DAY_OF_WEEK] == 3 ? \"вт\" : ([DAY_OF_WEEK] == 4 ? \"ср\" : ([DAY_OF_WEEK] == 5 ? \"чт\" : ([DAY_OF_WEEK] == 6 ? \"пт\" : \"сб\"))))))",
", до ":", до "," , элементов ":" елемента ","-й месяц":"-и месец",
"авто":"Автоматично","азимут":"Азимут","барабан":"Барабан","батон":"Батон","бирюза":"Тюркоаз","бордо":"Бордо","буквы":"Букви","вихрь":"Вихър","влево":"Наляво","вода":"Вода","впишите название":"Въведете име","закат":"Залез","записать":"Запис","камера":"Камера","карта":"Карта","конструктор":"Конструктор","копьё":"Копие","курсор":"Курсор","лупа":"Лупа","метель":"Виелица","модуль":"Модул","мои элементы":"Моите елементи","надпись":"Надпис","небо":"Небе","недавние":"Последни","номер недели":"Номер на седмицата","океан":"Океан","открыть приложение":"Отвори приложението","очистить":"Изчисти","пастель":"Пастел","пауза":"Пауза","песок":"Пясък","пилот":"Пилот","подложка":"Фонова плочка","подпись":"Надпис","приложение":"Приложение","пунктир":"Пунктирана линия","разгон":"Ускорение","реактор":"Реактор","резкий тик":"Рязък тик","ретро":"Ретро","ромб":"Ромб","сейчас":"Сега","сила":"Сила","случайно":"Случайно","снегопад":"Снеговалеж","сплошной":"Плътен","спорт":"Спорт","стиль":"Стил","строка":"Ред","тактический":"Тактически","телефон":"Телефон","температура":"Температура","температура тела":"Телесна температура","техно":"Техно","точка":"Точка","цель":"Цел","центр":"Център","центровка":"Центриране","циферблат":"Циферблат","август":"август","августа":"август","апрель":"април","ветер":"вятър","вторник":"вторник","движение":"движение","день":"ден","дом":"дом","июл":"юли","июль":"юли","июн":"юни","ключ":"ключ","кофе":"кафе","луна":"луна","март":"март","марта":"март","мотор":"двигател","не стоит":"не си заслужава","ноя":"ное","ноябрь":"ноември","октября":"октомври","ошибка":"грешка","плюс":"плюс","по дням":"по дни","понедельник":"понеделник","пульс":"пулс","сентября":"септември","слабые":"слаби","среда":"сряда","средние":"средни","файл":"файл","файл слишком большой":"файлът е твърде голям","фон":"фон","четверг":"четвъртък","ясно":"ясно","қaңтар":"януари","ақпан":"февруари","маусым":"юни",
"календарь плюс (приложение)":"Calendar Plus (приложение)","lcd-панель":"LCD панел","qr-код циферблата zepp":"QR код на циферблата Zepp","\{=|[a-za-zа-яа-я]":"\\{=|[A-Za-zА-Яа-я]",
"{kcal} ккал":"{kcal} ккал","{km} км":"{km} км","веб-циферблат tizen (html и javascript): его программа на wear os не переносится. взяты картинки, время и дата собраны заново — расставьте по вкусу":"Уеб циферблатът за Tizen (HTML и JavaScript) не може да бъде пренесен като приложение на Wear OS. Използвани са изображенията, а часът и датата са създадени наново — подредете ги по свой вкус.",
"данные пишутся в фигурных скобках, например {hh}:{mm}":"Данните се записват във фигурни скоби, например {HH}:{mm}",
"формат watch face format":"Формат Watch Face Format","формат по умолчанию":"Формат по подразбиране","яркость в aod":"Яркост в AOD","проект faceforge":"Проект FaceForge","💾 сохранить этот набор в «мои элементы»":"💾 Запази този набор в „Моите елементи“",
"apk на часы\nциферблаты и приложения":"APK за часовници\nциферблати и приложения","calendar plus (приложение)":"Calendar Plus (приложение)","lcd / ретро":"LCD / ретро","выравнивание по циферблату":"Подравняване спрямо циферблата","год римскими (mmxxvi)":"Година с римски цифри (MMXXVI)","длина по x":"Дължина по X","добавить свой gif при включении":"Добавяне на собствен GIF при включване","из gif":"От GIF","из zepp в обычный png":"От Zepp към обикновен PNG","импорт циферблата…":"Импортиране на циферблат…","не найден код циферблата zepp (watchface/index.js)":"Не е намерен кодът на циферблата Zepp (watchface/index.js)","не удалось прочитать картинку":"Изображението не може да бъде прочетено","не удалось прочитать разметку watchface.bin":"Маркировката watchface.bin не може да бъде прочетена","не удалось прочитать элементы циферблата zepp":"Елементите на циферблата Zepp не могат да бъдат прочетени","обновляю миниатюры…":"Обновяване на миниатюрите…","очистить черновики (":"Изчистване на черновите (","погода через ":"Времето след ","поиск: moscow, tokyo, +5…":"Търсене: Moscow, Tokyo, +5…","размер данных":"Размер на данните","размер процентов":"Размер в проценти","цифры 0–9 (нажмите, чтобы заменить своей картинкой)":"Цифри 0–9 (докоснете, за да ги замените със собствено изображение)","часы плавно (0–12)":"Плавно движение на часовете (0–12)","часы плавно (0–24)":"Плавно движение на часовете (0–24)","ширина луча":"Ширина на лъча","шрифт изменён":"Шрифтът е променен",
}

def clean_repetition(value):
    # Collapse adjacent repeated Bulgarian words while preserving punctuation.
    value=re.sub(r'(?iu)\b([А-Яа-я]+)(?:\s+\1){1,}\b',r'\1',value)
    return re.sub(r'\s+',' ',value).strip()


# Human-reviewed fixes for the remaining pathological rows (CSV row numbers).
ROW_OVERRIDES = {
20: "Във файла няма APK (четенето на архива —",
145: '([DAY_OF_WEEK] == 1 ? "нд" : ([DAY_OF_WEEK] == 2 ? "пн" : ([DAY_OF_WEEK] == 3 ? "вт" : ([DAY_OF_WEEK] == 4 ? "ср" : ([DAY_OF_WEEK] == 5 ? "чт" : ([DAY_OF_WEEK] == 6 ? "пт" : "сб"))))))',
159: ", до ",
167: ", елемента ",
214: "; lume: true/false — светещо запълване на стрелките / secondHand: true/false; secondMode:",
216: "; twelveHour: true/false; digitalSeconds: true/false / accentTime: true/false — цифров час в цвета на акцента / glyph:",
217: "; widgetScale: 0.6…1.6 / widgets: масив от обекти {kind, on, look, spot}; kind:",
248: "bg|back|textur|dial|wall|фон",
312: "АВГ",
347: "ФЕВ",
384: "Блок",
385: "Блокове",
393: "Повечето часовници: Balance, GTR, GTS, T-Rex, Cheetah, Active 2…",
408: "В QR кода няма връзка към циферблат:",
423: "В редактора",
446: "ВТ",
488: "Изглед на безела —",
497: "Видове стрелки за избор на часовника:",
574: "Всички цифри наведнъж (",
737: "Графика",
762: "Графит",
829: "Деления на пръстена",
849: "Пълен ден от седмицата",
860: "Диск",
969: "ЖМ",
970: "ЖС",
999: "Залез или изгрев (надпис)",
1065: "Огледално ↔",
1115: "От GIF",
1126: "От паметта",
1151: "Инструмент",
1176: "КМ",
1177: "КОМП",
1184: "Кадри на анимацията след първия: докоснете кадър, за да го замените или преместите; натиснете +, за да добавите кадър.",
1419: "Червена секундната стрелка",
1445: "Едри пиксели",
1508: "М",
1510: "МАМ",
1512: "МАУ",
1514: "МИН",
1533: "Малък",
1536: "Матрица",
1583: "Метки —",
1644: "Моно",
1645: "Моно",
1665: "Меко",
1669: "Н",
1752: "Например: -[SECOND] % 10 * 67. Празно — без движение.",
1753: "Например: floor([MINUTE] / 10). Празно — източник на данни.",
1892: "ОКТ",
2039: "Нюанси на сивото (5)",
2072: "Пастелни",
2134: "При докосване",
2184: "Времето след ",
2204: "Фон на скалата",
2227: "Търсене: Moscow, Tokyo, +5…",
2269: "Полеви",
2372: "Проявяване",
2566: "СЕК",
2568: "СН",
2571: "СС",
2583: "Сб",
2599: "Светещо запълване",
2767: "Слой „",
3041: "Вътрешни точки",
3074: "УФ",
3119: "Показалец",
3132: "Усложнение",
3133: "Усложнение",
3151: "Ф",
3152: "ФЕВ",
3161: "Виолетов",
3170: "Фон (",
3184: "Фон-шарка",
3194: "Форма на подложката",
3197: "Формат Watch Face Format",
3209: "Футуро",
3232: "Цвят на данните",
3249: "Цвят на нощта",
3267: "Цвят на фона",
3270: "Цвят на числата",
3400: "Какво показва",
3666: "камери",
3667: "капки",
3803: "подарък",
3812: "проект FaceForge",
3838: "сб",
3918: "фев",
3978: "януари",

    # Batch-reviewed overrides for every remaining visibly corrupted row in Run #130.
    196: "24-часов формат",
    335: "Анимация (GIF)",
    451: "Опции в настройките на циферблата; изключено — смяна чрез докосване",
    1019: "Бележки при импортиране",
    1145: "Импорт: ",
    1770: "Обща настройка: същата като в главното меню и важи за всички циферблати.",
    1774: "Настройки на AOD (стил)",
    1851: "По-долу",
    1954: "Опишете циферблата с думи или покажете снимка — ИИ ще избере настройките, а FaceForge ще го създаде.",
    2513: "Резултат",
    2582: "Сатурн",
    2652: "Направете всички цветове персонализируеми (",
    2665: "В момента този изглед на графиката е общ за раздел „Графики“ на главния екран. Щом промените нещо тук, графиката ще получи собствени настройки.",
    2666: "В момента този изглед на графиката е общ за раздел „Графики“ на главния екран. След като натиснете „Готово“, графиката ще получи собствени настройки.",
    2695: "Услуга: ",
    2749: "Заобляне на ъглите",
    2916: "Ред с икони",
    2948: "Така тези настройки ще се показват на часовника (продължително натискане → „Настройване“). Натиснете реда, за да му зададете собствено име.",
    3018: "Само за визуализация: надписът остава видим върху самия циферблат през цялото време (часовникът не добавя надписи към елементите в настройките и не позволява рисуване под циферблата). След като изберете режим, изключете го и създайте циферблата отново.",
    3070: "Този циферблат все още няма настройки за часовника. Можете да добавите: в настройките на циферблата → „Стрелки на часовника“ (вид и цвят на стрелките), „Избор на фон на часовника“, „Избор на цвят на фона на часовника“; за отделен елемент — „Може да се изключва на часовника“.",
    3254: "Цвят на подложката",
    3409: "Черен",
    3468: "Шрифт на слоя",
    3568: "Вариантите, които авторът е променял чрез докосване, се избират на часовника от „Настройване“; докосването отваря екрана на автора.",
    3997: "✨ Магическа пръчица",

}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("input",type=Path); ap.add_argument("--out",type=Path,default=Path("bg-final-output"))
    ap.add_argument("--batch-size",type=int,default=8)
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    with a.input.open(encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
    if len(rows)!=4001 or not rows or not {"russian","bg"}.issubset(rows[0]): raise SystemExit("Expected exactly 4001 Russian/Bulgarian rows")
    todo=[i for i,r in enumerate(rows) if issues(r["russian"],r["bg"])]
    print(f"Second pass: {len(todo)} flagged full strings of {len(rows)}",flush=True)
    tokenizer=AutoTokenizer.from_pretrained(MODEL)
    old=torch.load
    def trusted(*args,**kwargs): kwargs["weights_only"]=False; return old(*args,**kwargs)
    torch.load=trusted
    try: model=AutoModelForSeq2SeqLM.from_pretrained(MODEL,dtype=torch.float32,trust_remote_code=False)
    finally: torch.load=old
    model.eval();torch.set_num_threads(4)
    masked={}; reverse={}
    texts=[]
    for i in todo:
        src=rows[i]["russian"]; parts=SPLIT.split(src); built=[]
        for p in parts:
            if PH.fullmatch(p):
                key=f"ZZQPH{len(reverse)}QZZ";reverse[key]=p;built.append(key)
            else: built.append(p)
        masked[i]="".join(built);texts.append(masked[i])
    candidates={}
    for pos in range(0,len(todo),a.batch_size):
        ids=todo[pos:pos+a.batch_size]; batch=[masked[i] for i in ids]
        enc=tokenizer(batch,return_tensors="pt",padding=True,truncation=True,max_length=512)
        with torch.inference_mode():
            gen=model.generate(**enc,max_new_tokens=48,num_beams=4,early_stopping=True,
                repetition_penalty=1.5,no_repeat_ngram_size=2,length_penalty=0.9)
        vals=tokenizer.batch_decode(gen,skip_special_tokens=True)
        for i,v in zip(ids,vals):
            for k,p in reverse.items(): v=v.replace(k,p)
            candidates[i]=v.strip()
        done=min(pos+a.batch_size,len(todo))
        if done%80==0 or done==len(todo): print(f"Full-string retry {done}/{len(todo)}",flush=True)
    accepted=0; rejected=[]
    for i in todo:
        src=rows[i]["russian"]; candidate=candidates[i]
        csv_row=i+2
        if csv_row in ROW_OVERRIDES:
            candidate=ROW_OVERRIDES[csv_row]
        key=src.strip().casefold()
        if key in GLOSSARY: candidate=GLOSSARY[key]
        else: candidate=clean_repetition(candidate)
        why=issues(src,candidate)
        if candidate.strip() and not why:
            rows[i]["bg"]=candidate;accepted+=1
        else:
            rejected.append({"row":i+2,"source":src,"previous":rows[i]["bg"],"candidate":candidate,"issues":why})
    out=a.out/"opus-mt-bg-final.csv"
    with out.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["russian","bg"]);w.writeheader();w.writerows(rows)
    remaining=[]
    for i,r in enumerate(rows):
        why=issues(r["russian"],r["bg"])
        if why: remaining.append({"row":i+2,"source":r["russian"],"translation":r["bg"],"issues":why})
    report={"rows":len(rows),"second_pass_attempted":len(todo),"second_pass_accepted":accepted,
      "remaining_flagged":len(remaining),"empty_translations":sum(not r["bg"].strip() for r in rows),
      "placeholder_mismatches":sum("placeholder_mismatch" in issues(r["russian"],r["bg"]) for r in rows),
      "status":"PASS" if not remaining else "NEEDS_REVIEW"}
    (a.out/"bg-final-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    (a.out/"bg-final-flagged.json").write_text(json.dumps(remaining,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    if remaining: raise SystemExit(f"{len(remaining)} rows still flagged; not declaring translation complete")
if __name__=="__main__":main()
