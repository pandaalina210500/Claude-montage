# -*- coding: utf-8 -*-
"""Single source of truth for the ALINA AI CREATOR production.

Everything (documents, animatic, final edit) is generated from this file.
"""

PROJECT_TITLE = "Идеядан дайын видеоға дейін"
AUTHOR = "ALINA AI CREATOR"
HANDLE = "@kenesbaialina_2121"

# ---------------------------------------------------------------- sources
SOURCES = {
    # folder «Для монтажа» (Google Drive id 1UHFsaSDpSdiIFPlMnbtFw10xhsjzL_C2)
    "M01": dict(file="montage/M01_typing_portfolio_frames.png", drive="1eBfBveiZBHczErUFjiILnhUFHxEQiXC4", orig="8BAE9DBC-CB54-4D8A-8D45-FCAC1ECD897D.png",
                desc="Алина печатает на ноутбуке, рука у щеки; над ней 4 светящихся кадра (девушка, всадник, пара, снежный барс); на столе раскадровка карандашом", use="S04 (C05), кроп рук — S06 (C07)"),
    "M02": dict(file="montage/M02_idea_bulb_pen.png", drive="1ZupOIAibfLPttKdxAT_LvlAbBwfD0kha", orig="4EC9C533-532D-48A0-BC0F-9F14B6A9A035.png",
                desc="Задумчиво смотрит вверх с ручкой у подбородка; неоновая лампочка-идея, эскизы превращаются в фото (юрта, всадник с беркутом, девушка в такия), хлопушка", use="S03 (C03)"),
    "M03": dict(file="montage/M03_reaching_filmstrips_headphones.png", drive="1OH0am-IjF_IUXGQX_u0P7yHb6MADSDJX", orig="A597E159-F580-45CD-9AEF-FDBB6BCBF40A.png",
                desc="Тянется рукой к светящимся кинолентам (орёл, пара, всадник, барс); наушники и камера на столе", use="S06 (C08), референс для кадра в наушниках (K1)"),
    "M04": dict(file="montage/M04_hoodie_logo_offering_hand.png", drive="1UyZw3xPqvWNokX7GmU6gwTKUmm3O0cs2", orig="07CDD2D0-1CB4-49D7-9B77-CFB073E416C1.png",
                desc="Худи с надписью ALINA AI CREATOR, протягивает ладонь с искрами к зрителю; неон AI; киноленты с героями", use="S08 (C10) — сравнение «статичный кадр → анимация»; обложки"),
    "M05": dict(file="montage/M05_TITLE_poster_cover_ref.png", drive="13iPhr7motbwD_okfirfWukp9WHdbnl7D", orig="899E90FD-0A1F-446C-AC4C-AD90FC135678.png",
                desc="Постер с названием проекта «Идеядан дайын видеоға дейін», цепочка этапов Идея→Сценарий→Кадрлар→Анимация→Дыбыс→Монтаж→Дайын видео", use="Референс обложки и инфографики этапов"),
    "M06": dict(file="montage/M06_reaching_viewer_filmstrip_spiral.png", drive="17sXMlGB0B5iAAUQ8WasBSSL88hNohQuI", orig="5F096517-270C-42AC-8C78-25C48CA37492.png",
                desc="Протягивает руку к зрителю, спираль киноленты (орёл, пара, конь, барс), хлопушка, камера", use="S12 (C15)"),
    "M07": dict(file="montage/M07_holo_sketch_to_image_timeline.png", drive="1cYZta_kw0xL7AHVvDLvrQsb6rbVth36q", orig="288AA0D4-B968-4524-850A-58BEE5469681.png",
                desc="Голографические экраны: эскиз → готовое изображение девушки с конём; внизу монтажная дорожка; восторг", use="S07 (C09)"),
    "M08": dict(file="montage/M08_standing_proud_monitor.png", drive="1VLSMg7yT7Yq_Ev7lFJ8ElgdoEFoPBCD5", orig="6B9ADA29-CF82-4164-B22C-7A7ED3BAF1B4.png",
                desc="Стоит со скрещёнными руками, в полный рост (джинсы), большой монитор со степью и юртой, ноутбук с монтажом, киноленты", use="S12 (C14)"),
    "M09": dict(file="montage/M09_holo_storyboard_character_sheets.png", drive="18maX-0nN_rrHL4Ujo5JVt-drWaTp8aWU", orig="07BDFC0D-9179-4134-B091-9CCC895AEC12.png",
                desc="Рука на мышке, голографическая доска: раскадровка → батыр → развороты персонажа → локации", use="S10 (C12)"),
    "M10": dict(file="montage/M10_character_design_palette.png", drive="18-4q8AaryRcK-KgOJQqWgtCDfKHv5ZYL", orig="BA1F756C-95A0-4DD9-9EC9-C61F89E5C1D3.png",
                desc="Печатает, рука у щеки; карточки персонажей (палитра, развороты, батыр, барс, мальчик, 3D-сетка), эскизы лиц на столе", use="S05 (C06), кроп лица — S11 (C13)"),
    "M11": dict(file="montage/M11_portal_steppe_hand_to_camera.png", drive="1a_j7M2OTXKXqFEUNLIZFQSIujrIEYN1H", orig="133AC8EC-06BA-42C2-BA0F-A96E9D31678B.png",
                desc="Тянет руку в камеру, за спиной портал в степь (горы, юрты, всадники, беркут)", use="S12 финал-приглашение (C16), обложка"),
    "M12": dict(file="montage/M12_hand_on_cheek_smile_filmstrips.png", drive="1v3cZ7GUPX1t_o5sbpCCoAPad9_Apt0eS", orig="CA963145-F5E0-4994-B068-C9508B5847C4.png",
                desc="Смотрит в камеру, рука у щеки, тёплая улыбка; киноленты (барс, замок, всадник, девушка, мальчик)", use="S01 крючок (C01)"),
    "M13": dict(file="montage/M13_glowing_worlds_palm_up.png", drive="1EapsIYEhSIHgcucO77sgu6wURe1JP_lM", orig="815C047F-3D90-464A-BEF5-A2F62B8FEDEA.png",
                desc="Ладонь вверх, светящиеся кольца-миры (замок с драконом, батыр с флагом Казахстана, пара, мальчик с барсом)", use="S02 (C02)"),
    "M14": dict(file="montage/M14_writing_notebook_bulb.png", drive="1UWy4D9Han7RGlqkKOwCM61IqAKfFBzUW", orig="F4D7E0AE-A404-49B1-AB01-1BC2DF2A7B00.png",
                desc="Пишет в блокноте, смотрит на светящуюся лампочку; летают эскизы и фото (всадник, горы, юрта, замок)", use="S03 (C04)"),
    "M15": dict(file="montage/M15_DUP_character_design_palette.png", drive="11uSFumrAy1LTpXqCiuHiiruU8xagpByO", orig="BA1F756C-95A0-4DD9-9EC9-C61F89E5C1D3.png",
                desc="ДУБЛИКАТ M10 (побайтно идентичен, md5 aad1ad38…)", use="Не используется (дубликат)"),
    # folder «Мои работы» (Google Drive id 1eQuvmWeo6irh1VTMf2trAKgTXGkiKFPz)
    "W01": dict(file="works/W01_contact_sheet_0-8s_turban_dialogue.png", drive="183vOs299P6CCClGahgyBkmxuf1hPWRTj", orig="80FBF29A-CC09-43FC-8106-B95C151D9F01.png",
                desc="Лист кадров анимации 0–8 с: мужчина в чалме и девушка в платке, диалог (реальные кадры анимированной работы)", use="S08 — доказательство «кадры оживают», S12"),
    "W02": dict(file="works/W02_night_steppe_horse_stars.png", drive="11-yc01qq_qO7BW1AMi4W88AmpBSky1_j", orig="963D1871-CC45-44C2-91C7-BAC0E61A80AB.png",
                desc="Ночная степь, путник с конём смотрит на Жетіқарақшы (Большую Медведицу), луна, горы", use="S01 крючок, S02, S12"),
    "W03": dict(file="works/W03_ad_NAVI_RizyqSauda.png", drive="1sRwboIsNIk6P_1cY-yCLfu8KwqITHckB", orig="540BFE60-6C45-4AE9-81BE-660D96390D06.png",
                desc="Реклама NAVI (корнишоны, варенье) для Rizyq Sauda Distribution — девушка в национальном камзоле", use="S12 «Жарнама жасай аласыз»"),
    "W04": dict(file="works/W04_ad_beauty_salon_course.png", drive="1BS_ARRiaR9E12n_q9sCcsBJly-kkXRLl", orig="94DC6D01-AE4D-4732-8B03-6FBC25A2DF57.png",
                desc="Сұлулық салоны: «Оқыту курсы» (маникюр, педикюр, шугаринг, ламинирование), мастер Жанна", use="S12 «табыс көзі»"),
    "W05": dict(file="works/W05_ad_beauty_salon_heart.png", drive="1Jl0p_sZ7KLuwGXua2iMab-eJQnl23nEH", orig="89BF2C95-7502-4592-B6FE-C9A357DF90D5.png",
                desc="Сұлулық салоны: Жанна с сердцем из рук, «Ең бастысы — өз жұмысыңды жақсы көру!»", use="S12 «Жарнама»"),
    "W06": dict(file="works/W06_landscape_blue_dome_well.png", drive="1pOGgOBVtg5NcrSIasu8aI6VtvoMomG57", orig="BD353702-F187-43D8-A089-2A534E79A5AD.png",
                desc="Рассвет в горах: кирпичное строение с голубым куполом, старый колодец с ведром, туман", use="S01, S02 (мир в портале)"),
    "W07": dict(file="works/W07_ad_RizyqSauda_Kyzylorda_NY.png", drive="1_tcvYGByMkKCqKz0NrTCxuxlM4Pp3YW4", orig="8A6BEB2E-3175-4A1B-8558-67E0D493BCF3.png",
                desc="Новогодний постер Rizyq Sauda Distribution — Қызылорда қаласы, ночная набережная", use="S12 «Жарнама»"),
    "W08": dict(file="works/W08_cake_emotions_story.png", drive="1IBE1uIMuXcaZlsxHFd6iHvZBCJJdgC4C", orig="B6C3C3A6-E286-444E-A22B-B3D67F12796D.png",
                desc="Сюжет: девушка ест торт / в голове спорят персонажи Лень, Эмоция, Логика, Жадность, Злость", use="S05 (персонажи), S12 «Мультфильм»"),
    "W09": dict(file="works/W09_couple_sofa_16x9.png", drive="17_j8qeBNNXpWJENLyTBheZenoBwzXhV9", orig="516A88D1-F203-48F5-B041-7ECBF2DCC809.png",
                desc="Пара смеётся на диване, вечерний город (горизонтальный 16:9)", use="S01, S07"),
    "W10": dict(file="works/W10_raiders_aul_epic.png", drive="1g4bmjhXSpaJF4yKttYW5VnhaEvWsIPdy", orig="3A910391-0574-492A-AD85-497CE32257F8.png",
                desc="Эпик: всадники-захватчики врываются в аул на закате, люди спасаются", use="S01 первый кадр-крючок, S12"),
}

# --------------------------------------------------------------- identity
IDENTITY = ("Keep the exact same 3D animated young woman from the start frame: same face shape, brown eyes, eyebrow shape, "
            "long wavy chestnut-brown hair with a messy bun, gold hoop earrings, cream hoodie, natural body proportions, "
            "and the same premium stylized 3D animated feature-film look with warm golden and purple lighting.")
SAFE = ("Her lips stay softly closed or gently smiling, she does not talk. Smooth natural motion, correct anatomy, hands with five fingers, "
        "no face morphing, no flicker, no extra people, no new text or logos, vertical 9:16.")
SAFE_HANDS = ("Realistic hands with five fingers, smooth natural motion, no morphing, no flicker, no new text or logos, vertical 9:16.")

# ---------------------------------------------------------------- AI clips
# start: source key (or crop / keyframe), dur: seconds requested from the model
CLIPS = [
    dict(id="C01", scene="S01", start="M12", dur=8, camera="slow push-in", emotion="тёплая загадочная улыбка",
         prompt="She slowly lifts her gaze straight into the camera with a warm, mysterious smile and gently opens the fingers of the hand under her chin; "
                "tiny golden particles emerge from her fingertips and float upward. Natural blinking, soft breathing, loose strands of hair sway. "
                "The glowing film strips behind her slowly drift and curl, warm lamp light and purple reflections shimmer. Slow cinematic push-in toward her face."),
    dict(id="C02", scene="S02", start="M13", dur=8, camera="slow orbit right, parallax", emotion="восторг, уверенность",
         prompt="The glowing golden rings containing cinematic worlds swirl slowly above her open palm, light trails spiral upward and sparkles drift; "
                "inside the rings the scenes subtly come alive: the flag waves, clouds move, the snow leopard blinks. She follows the light with her eyes, "
                "excited and confident, natural blinking, soft breathing, hair moving gently. Smooth slow camera orbit to the right with beautiful parallax depth."),
    dict(id="C03", scene="S03", start="M02", dur=7, camera="push-in medium → close", emotion="задумчивость → творческий восторг",
         prompt="She looks up at the glowing idea light bulb and gently taps the pen against her chin; her expression shifts from thoughtful curiosity to creative excitement with a bright smile. "
                "The bulb pulses brighter, the floating sketches and photos drift along the golden light ribbon, sparkles twinkle, the sunset outside the window glows. "
                "Slow camera push-in from a medium shot toward her face."),
    dict(id="C04", scene="S03", start="M14", dur=6, camera="tilt down face → hand", emotion="мечтательность, начинает писать",
         prompt="She gazes dreamily up at the glowing light bulb and smiles, then lowers her eyes to the notebook and writes with natural pen movement. "
                "The golden swirl around the bulb rotates slowly and the floating sketches sway gently. Camera tilts slowly down from her face to her writing hand."),
    dict(id="C05", scene="S04", start="M01", dur=8, camera="medium → closer, parallax", emotion="сосредоточенность, лёгкая улыбка",
         prompt="She types naturally on the laptop keyboard with relaxed fingers, smiling softly and glancing up at the floating glowing picture frames. "
                "The frames light up one after another from top to bottom and drift slightly, golden sparkles flow between them toward the laptop, the desk lamp glows warmly. "
                "Slow camera move from a medium shot to a closer shot, gentle parallax."),
    dict(id="C06", scene="S05", start="M10", dur=8, camera="slide left → right", emotion="вдумчивый выбор, довольный кивок",
         prompt="She studies the floating holographic character design cards with a thoughtful smile, then gives a small satisfied nod. "
                "The cards slide gently upward one after another and softly glow, the character portraits on them shimmer, purple and golden particles drift. "
                "Her fingers keep typing lightly. Smooth camera slide from left to right with gentle parallax."),
    dict(id="C07", scene="S06", start="M01c", dur=6, camera="very slow push-in, macro", emotion="(руки крупно)", hands_only=True,
         prompt="Close-up: her hands type naturally on the glowing laptop keyboard, fingers moving with a realistic rhythm. Tiny golden particles rise from the keys and float up past the open notebook; "
                "the pencil storyboard sketches on the desk catch soft moving warm light. Very slow push-in, shallow depth of field."),
    dict(id="C08", scene="S06", start="M03", dur=7, camera="push-in, parallax", emotion="мечтательная улыбка",
         prompt="She reaches up gracefully toward the glowing film strips; as her fingertips approach, the frames on the strips light up brighter, the strips slowly flow together "
                "and golden sparkles swirl into a single point of light. She smiles dreamily, natural blinking, hair moving softly, steam rising from the mug. Slow cinematic push-in with parallax."),
    dict(id="C09", scene="S07", start="M07", dur=7, camera="reveal up, DOF shift", emotion="искреннее восхищение",
         prompt="On the holographic screens the pencil sketch transforms into the colorful finished image with a soft magical shimmer sweeping across it, light flowing along the arrow between them. "
                "She watches with genuine excitement: eyes widening, a delighted smile, hands slightly open in wonder, natural blinking. Slow cinematic camera reveal moving slightly upward with a subtle depth-of-field shift."),
    dict(id="C10", scene="S08", start="M04", dur=8, camera="push-in, parallax", emotion="кадр оживает, улыбка теплеет",
         prompt="The shot begins completely still, then slowly comes to life: the golden sparkles in her open palm start to twinkle and float, her hair begins to move in a gentle breeze, "
                "she blinks, breathes and her smile grows warmer, the film strips behind her start to flow, steam rises from the mug, the light shifts softly. Smooth cinematic push-in with realistic parallax."),
    dict(id="C11", scene="S09", start="K1", dur=8, camera="slow push-in to face", emotion="вслушивается → довольная улыбка",
         prompt="Wearing the headphones, she listens carefully to a voice recording with eyes half-closed in concentration, gently adjusts the laptop touchpad, "
                "then smiles happily when the sound is right and nods softly. Soft glowing sound waves pulse in the air near the microphone. Warm cinematic light, slow camera push-in toward her face."),
    dict(id="C12", scene="S10", start="M09", dur=8, camera="dolly right, parallax", emotion="концентрация → удовлетворение",
         prompt="She moves the mouse with small precise movements, eyes following the holographic editing board; the panels light up one after another from left to right, "
                "small frames slide into place along the glowing lines and light pulses travel across the board. She concentrates, then smiles with satisfaction. Smooth slow camera dolly to the right with parallax."),
    dict(id="C13", scene="S11", start="M10c", dur=7, camera="close-up, subtle push", emotion="удивление → смущение → смех",
         prompt="She looks at the laptop screen, her eyebrows suddenly rise in surprise, her expression turns into mild amused confusion, then she bursts into a natural warm laugh, "
                "closing her eyes and shaking her head slightly, and goes back to typing with a smile. Expressive eyebrows, natural facial animation, the holographic cards behind her drift gently. Slow subtle push-in."),
    dict(id="C14", scene="S12", start="M08", dur=8, camera="slow pull-back", emotion="гордость → вдохновляющая улыбка в камеру",
         prompt="She stands confidently with her arms crossed, looks proudly at the big screen beside her, then turns her head toward the camera with a warm, inspiring smile. "
                "The glowing film strips around the studio slowly flow, the eagle on the screen flaps its wings, sparkles drift. Slow cinematic camera pull-back revealing the whole creative studio."),
    dict(id="C15", scene="S12", start="M06", dur=7, camera="push toward hand", emotion="приглашение",
         prompt="She stretches her open hand toward the camera as an invitation; golden light ribbons spiral from her fingertips through the floating film strips and the scenes on the film frames gently come alive. "
                "Warm inspiring smile, natural blinking, hair moving softly. Slow camera push toward her hand."),
    dict(id="C16", scene="S12", start="M11", dur=8, camera="slow pull-back", emotion="радостное приглашение в портал",
         prompt="She reaches her hand toward the camera with a joyful welcoming smile, inviting the viewer into the glowing portal behind her; inside the portal horsemen ride across the steppe, "
                "the eagle soars and the yurts glow at sunset while the portal ring swirls with golden and purple light. Natural blinking, hair moving in a soft breeze. Slow cinematic camera pull-back."),
]

# New keyframe (not present in the Drive folder): Alina in headphones (scene 09)
KEYFRAMES = [
    dict(id="K1", scene="S09", refs=["M03", "M01"], model="nano_banana_pro",
         prompt="Using the reference images, create a new frame of the exact same 3D animated character: same face, brown eyes, eyebrow shape, long wavy chestnut hair with a messy bun, "
                "gold hoop earrings, cream hoodie, same premium Pixar-like 3D style and warm golden-purple studio lighting. She sits at her creative desk wearing the cream over-ear headphones on her ears, "
                "listening carefully with softly focused eyes and a gentle smile; a small studio condenser microphone on a stand in front of her, an open laptop, a subtle glowing golden sound waveform "
                "floating in the air beside the microphone, cozy studio with plants, a film reel and a warm lamp, purple neon accents. Vertical 9:16 medium close-up. No text, no logos."),
]

CROPS = {  # derived start frames (crop of an approved image, no new content)
    "M01c": dict(src="M01", geom="500x889+220+640", desc="крупный план рук на клавиатуре + блокнот + раскадровка"),
    "M10c": dict(src="M10", geom="560x996+150+250", desc="крупный план лица и ноутбука"),
}

# ------------------------------------------------------------------ scenes
# vo: key of the voice line; stage: on-screen stage chip; inserts: real works shown in the scene
SCENES = [
    dict(id="S01", title="Қиялдың күші", vo=["S01"], stage=None, tone="жұмбақ, баяу, қызықтыра",
         plan="0–3 с: быстрые кадры работ (W10 → W02 → W09 → W06 → W08) со вспышками и свистом; затем C01 — Алина смотрит в камеру; переход: наезд в светящийся портал",
         transition_out="portal"),
    dict(id="S02", title="Мүмкіндіктер әлемі", vo=["S02"], stage=None, tone="таңғалу, сенімділік, шабыт",
         plan="C02 (ладонь, миры) → работы в круглом портале: W06, W02; переход: киноленты → поток частиц к ноутбуку",
         transition_out="particles"),
    dict(id="S03", title="Барлығы идеядан басталады", vo=["S03"], stage="ИДЕЯ", tone="жылы, әңгімелесу",
         plan="C03 (лампочка, ручка) → C04 (пишет в блокноте); переход: страница блокнота → цифровой документ",
         transition_out="page"),
    dict(id="S04", title="Идеядан сценарийге", vo=["S04"], stage="СЦЕНАРИЙ", tone="түсінікті, кәсіби, жеңіл",
         plan="C05 (печатает, кадры загораются по очереди) + графика: строки сценария складываются в раскадровку",
         transition_out="whip"),
    dict(id="S05", title="Кейіпкерлердің дүниеге келуі", vo=["S05"], stage="КЕЙІПКЕР", tone="шығармашылық шабыт",
         plan="C06 (карточки персонажей) → вставка W08 (персонажи-эмоции из работы Алины)",
         transition_out="zoom"),
    dict(id="S06", title="Промпт — қиялдың тілі", vo=["S06"], stage="ПРОМПТ", tone="қызықтыра, түсіндіру",
         plan="C07 (руки крупно) + графика-чипы «ЖАРЫҚ / КАМЕРА БҰРЫШЫ / ЭМОЦИЯ / ФОН» → C08 (элементы собираются в один кадр)",
         transition_out="flash"),
    dict(id="S07", title="Сөзден бейнеге", vo=["S07"], stage="КАДР", tone="таңғалу, қуаныш",
         plan="C09 (эскиз → готовое изображение) → W09 в голографической рамке",
         transition_out="zoom"),
    dict(id="S08", title="Суреттердің жандануы", vo=["S08"], stage="АНИМАЦИЯ", tone="жұмбақ пауза → таңғалу",
         plan="Стоп-кадр M04 (подпись «СУРЕТ») → тот же кадр оживает (C10, подпись «ВИДЕО»); лист кадров W01 0–8 с — реальные кадры анимации Алины",
         transition_out="wave"),
    dict(id="S09", title="Дауыс пен эмоция", vo=["S09"], stage="ДЫБЫС", tone="жылы, сезіммен",
         plan="C11 (Алина в наушниках, новый ключевой кадр K1) + анимированная звуковая волна; переход: волна → монтажная дорожка",
         transition_out="wave"),
    dict(id="S10", title="Барлығы бір оқиғаға айналады", vo=["S10"], stage="МОНТАЖ", tone="сенімді, кәсіби",
         plan="C12 (мышка, доска) + графика таймлайна, собранная из реальных клипов этого видео",
         transition_out="dissolve"),
    dict(id="S11", title="Бірден бәрі мінсіз бола ма?", vo=["S11"], stage=None, tone="әзілмен, табиғи күлкі",
         plan="C13 (удивление → смех) + иллюстрация «глючной генерации» (стилизованный сбой, не документальная запись) → исправленный кадр",
         transition_out="dissolve"),
    dict(id="S12", title="Қиялдан экранға дейін", vo=["S12a", "S12b", "S12c", "S12d", "S12e"], stage="ДАЙЫН ВИДЕО", tone="шабыттандыру, эмоцияны күшейту",
         plan="C14 (гордость) → монтаж работ под каждую фразу (история: W10, W02 / реклама: W03, W05, W07 / мультфильм: W08, W01 / доход: W04) → C15 → C16 (приглашение) → финальные титры",
         transition_out=None),
]

STAGES = ["ИДЕЯ", "СЦЕНАРИЙ", "КЕЙІПКЕР", "ПРОМПТ", "КАДР", "АНИМАЦИЯ", "ДЫБЫС", "МОНТАЖ", "ДАЙЫН ВИДЕО"]

# Subtitle keyword stems highlighted in gold
GOLD_STEMS = ["идея", "сценари", "кейіпкер", "промпт", "монтаж", "жасанды интеллект", "ai", "эй-ай", "анимаци", "дайын видео"]

END_TITLES = ["Қиялдан экранға дейін", "ALINA AI CREATOR", "@kenesbaialina_2121", "Пікірге AI деп жазыңыз!"]


def load_vo_lines(path):
    lines = {}
    for raw in open(path, encoding="utf-8"):
        raw = raw.rstrip("\n")
        if "|" in raw:
            k, v = raw.split("|", 1)
            lines[k] = v
    return lines
