"""Trilingual localization helpers for Ortida profile specialties, offers, locators, and notes."""

from __future__ import annotations

import re

# All 41 creator specialties in natural Uzbek (Latin) and Russian.
CREATOR_SPECIALTIES: dict[str, tuple[str, str]] = {
    "abdukarim-mirzayev": (
        "Hikoyachilik, podkastlar va media loyihalar",
        "Сторителлинг, подкасты и медиапроекты",
    ),
    "abdurashid-iminov": (
        "Restorator va Gōsht Group asoschisi",
        "Ресторатор и основатель Gōsht Group",
    ),
    "asal-littos": (
        "Oilaviy layfstayl, sayohat va video bloglar",
        "Семейный лайфстайл, путешествия и влоги",
    ),
    "aslbek-emir": (
        "Ko‘ngilochar Reels, pazandalik shoular va brend integratsiyalari",
        "Развлекательные Reels, кулинарные шоу и бренд-интеграции",
    ),
    "axror-alixonov": (
        "Texnologiya sharhlari, avtomobillar va tijoriy integratsiyalar",
        "Технообзоры, автомобили и коммерческие интеграции",
    ),
    "azimchik-vines": (
        "Qisqa komediya videolari, o‘yin promolari va sport lavhalari",
        "Короткие скетчи, игровые промо и спортивные ролики",
    ),
    "aziz-estet": (
        "Avtomobil, sport va layfstayl kontenti",
        "Автомобили, спорт и лайфстайл-контент",
    ),
    "bek-vines": (
        "Komediya skechlari, Reels va ONE23 asoschisi",
        "Комедийные скетчи, Reels и основатель ONE23",
    ),
    "bobur-mansurov": (
        "Komediya skechlari, fintex va iste’mol brendlari kampaniyalari",
        "Комедийные скетчи, финтех- и потребительские кампании",
    ),
    "dili-me": (
        "Komediya videolari, savdo tarmoqlari ochilishlari va sayohat kampaniyalari",
        "Комедийные видео, открытия магазинов и трэвел-кампании",
    ),
    "elmurod-haqnazarov": (
        "Stendap-komediya, aktyorlik va bank-fintex brend ambassadori",
        "Стендап-комедия, актёрская работа и амбассадор банковских брендов",
    ),
    "isomtv": (
        "Video ishlab chiqarish, hikoyachilik va Prodakshn kursi",
        "Видеопроизводство, сторителлинг и курс Prodakshn",
    ),
    "jahongir-latipov": (
        "Intervyular, LATMEDIA va MORZH agentliklari asoschisi",
        "Интервью, основатель агентств LATMEDIA и MORZH",
    ),
    "jahongir-xojayev": (
        "Teleboshlovchi, shouranner va Sariqbola Pizza asoschisi",
        "Телеведущий, шоураннер и основатель Sariqbola Pizza",
    ),
    "jamshidxon-ziyoxonov": (
        "Subyektiv hujjatli ko‘rsatuvi boshlovchisi va jurnalist",
        "Ведущий документального проекта Subyektiv и журналист",
    ),
    "kurbanoff-net": (
        "Fintex, bank va telekom tahlilchisi",
        "Аналитик финтеха, банковского сектора и телекома",
    ),
    "liil-khuramov": (
        "Pop-musiqa, moda va Pure by Liil brendi asoschisi",
        "Поп-музыка, мода и основатель бренда Pure by Liil",
    ),
    "lola-yuldasheva": (
        "Xonanda, brend ambassadori va madaniy loyihalar",
        "Певица, амбассадор брендов и культурные проекты",
    ),
    "mitti-me": (
        "Musiqiy parodiyalar, komediya videolari va ta’lim loyihalari",
        "Музыкальные пародии, комедийные ролики и образовательные проекты",
    ),
    "modumami": (
        "Pazandalik retseptlari, oilaviy layfstayl va sayohat videolari",
        "Кулинарные рецепты, семейный лайфстайл и путешествия",
    ),
    "momin-live": (
        "Komediya skechlari, fintex va ko‘ngilochar shoular",
        "Комедийные скетчи, финтех и развлекательные шоу",
    ),
    "muhammadjavohir-suratov": (
        "Frontend va dasturiy muhandislik o‘qituvchisi",
        "Преподаватель фронтенда и разработки ПО",
    ),
    "nozim-safari": (
        "Media sharhlar va jamoatchilik mavzulari",
        "Медиакомментарии и общественная повестка",
    ),
    "prettyman-bro": (
        "Ko‘cha intervyulari, restoran sharhlari va mobilografiya kurslari",
        "Уличные интервью, обзоры ресторанов и курсы мобилографии",
    ),
    "rayxonmi": (
        "Oilaviy layfstayl, kundalik mahsulotlar va savdo kampaniyalari",
        "Семейный лайфстайл, FMCG-кампании и ретейл-проекты",
    ),
    "saidazim-saidikromov": (
        "Ko‘chmas mulk ambassadori, layfstayl va avto kontent",
        "Амбассадор недвижимости, лайфстайл и автоконтент",
    ),
    "saidbek-arislandev": (
        "Full-stack dasturlash va IT-karyera mentorligi",
        "Full-stack разработка и менторство в IT-карьере",
    ),
    "seraphena": (
        "Koreys kosmetikasi, teri parvarishi va go‘zallik sharhlari",
        "Корейская косметика, уход за кожей и бьюти-обзоры",
    ),
    "seviwa": (
        "Layfstayl videolari, tadbirlar va sayohat hamkorliklari",
        "Лайфстайл-ролики, мероприятия и трэвел-коллаборации",
    ),
    "shahzoda-abdusalom": (
        "Moda, ko‘chmas mulk kampaniyalari va layfstayl videolari",
        "Мода, кампании в недвижимости и лайфстайл",
    ),
    "shahzoda-muhammedova": (
        "Aktrisa, liboslar dizayneri va media loyihalar",
        "Актриса, дизайнер одежды и медиапроекты",
    ),
    "shoxrux-ac": (
        "Avtomobil biznesi va AC Inomarka rahbari",
        "Автобизнес и руководитель AC Inomarka",
    ),
    "subyektiv": (
        "Hujjatli intervyular va surishtiruv loyihasi",
        "Документальные интервью и расследовательский проект",
    ),
    "teacher-azam": (
        "Ingliz tili, IELTS metodikasi va Englify asoschisi",
        "Английский язык, методика IELTS и основатель Englify",
    ),
    "texnoplov": (
        "Texnologiya sharhlari, gadjet testlari va IT ekotizimi",
        "Технообзоры, тесты гаджетов и IT-экосистема",
    ),
    "timur-alixonov": (
        "Komediya skechlari, telekom va fintex brend kampaniyalari",
        "Комедийные скетчи, телеком- и финтех-кампании",
    ),
    "troll-uz": (
        "Jamoatchilik sharhlari, raqamli madaniyat va taps.uz asoschisi",
        "Общественные комментарии, цифровая культура и основатель taps.uz",
    ),
    "ulugbek-rahimov": (
        "IELTS va akademik ingliz tili ta’limi",
        "IELTS и академический английский язык",
    ),
    "xushnudbek": (
        "Huquqiy tahlil, oliy ta’lim va jamoatchilik siyosati",
        "Правовой анализ, высшее образование и общественная политика",
    ),
    "yunka-a": (
        "Xalqaro sayohat videolari va turizm hamkorliklari",
        "Международные путешествия и туристические коллаборации",
    ),
    "zbs-podcast": (
        "Mualliflik podkasti va tijoriy video studiya",
        "Авторский подкаст и коммерческая видеостудия",
    ),
}

# Watchlisted target risk summaries in Uzbek and Russian (strictly factual, neutral tone).
TARGET_RISK_SUMMARIES: dict[str, tuple[str, str]] = {
    "imarat-development": (
        "Ko‘chmas mulk bo‘lib to‘lash reklamalari, xaridorlar shikoyatlari va Toshkent shahar IIBB tergovi bo‘yicha ochiq xabarlar kuzatilmoqda.",
        "Отслеживается в связи с массовой рекламой жилья в рассрочку, жалобами покупателей и сообщениями о расследовании ГУВД Ташкента.",
    ),
    "iman-invest": (
        "Chakana investitsiya reklamalari, mablag‘ yechish bo‘yicha bahslar va audit muhokamalari yuzasidan ochiq manbalar kuzatilmoqda.",
        "Отслеживается в связи с кампаниями розничных инвестиций, спорами о выводе средств и публичным обсуждением аудита.",
    ),
    "fin-signal-ring": (
        "Yuqori daromad va’da qiluvchi treyding signallari hamda blogerlar orqali tarqatiladigan takliflar kuzatilmoqda.",
        "Отслеживается в связи с торговыми сигналами с обещанием высокой доходности и координированным продвижением через каналы.",
    ),
    "konkurs-promo-syndicate": (
        "Tijoriy va moliyaviy homiylarga obunachi yo‘naltiruvchi ommaviy konkurslar tarmog‘i kuzatilmoqda.",
        "Отслеживается как сеть массовых розыгрышей и гивов для перелива аудитории к коммерческим и финансовым спонсорам.",
    ),
}

# Exact translations for documented commercial offers on human records.
OFFER_TRANSLATIONS: dict[str, tuple[str, str]] = {
    "40% discount on the courses named in the post.": (
        "Postda ko‘rsatilgan kurslar uchun 40% chegirma e’lon qilingan.",
        "В посте указана скидка 40% на перечисленные курсы.",
    ),
    "Applications accepted through 9 September 2026 according to this post.": (
        "Postga ko‘ra, arizalar 2026-yil 9-sentabrgacha qabul qilinadi.",
        "Согласно посту, приём заявок открыт до 9 сентября 2026 года.",
    ),
    "Code AXROR. The post advertises a 1+1 offer.": (
        "AXROR promokodi. Postda 1+1 aksiyasi e’lon qilingan.",
        "Промокод AXROR. В посте рекламируется акция «1+1».",
    ),
    "Code AXROR. The post does not state a discount amount.": (
        "AXROR promokodi. Postda chegirma miqdori ko‘rsatilmagan.",
        "Промокод AXROR. Размер скидки в посте не указан.",
    ),
    "Code PTP26DQSR. The post describes a 21,000 UZS discount on an order over 65,000 UZS, with first use by 27 April 2025.": (
        "PTP26DQSR promokodi: 65 000 so‘mdan yuqori buyurtmaga 21 000 so‘m chegirma (2025-yil 27-aprelgacha birinchi foydalanish).",
        "Промокод PTP26DQSR: скидка 21 000 сум на заказ от 65 000 сум при первом использовании до 27 апреля 2025 года.",
    ),
    "Code texnomocfest is described as providing a 20% ticket discount for the August 2024 festival.": (
        "TEXNOMOCFEST promokodi 2024-yil avgustdagi festival chiptalariga 20% chegirma berishi ko‘rsatilgan.",
        "Указано, что промокод TEXNOMOCFEST даёт скидку 20% на билеты фестиваля в августе 2024 года.",
    ),
    "Code texnoplov. The post describes a 50% discount on a one-month subscription.": (
        "TEXNOPLOV promokodi: bir oylik obunaga 50% chegirma ko‘rsatilgan.",
        "Промокод TEXNOPLOV: указана скидка 50% на месячную подписку.",
    ),
    "Code texnoplov. The post describes a 75,000 UZS discount and a sale ending 1 December 2025.": (
        "TEXNOPLOV promokodi: 75 000 so‘m chegirma, aksiya 2025-yil 1-dekabrgacha amal qilishi aytilgan.",
        "Промокод TEXNOPLOV: указана скидка 75 000 сум, распродажа до 1 декабря 2025 года.",
    ),
    "Colgate Total toothpaste and a Colgate toothbrush purchase at Korzinka; promotion dates October 5–November 5, 2026.": (
        "Korzinka’da Colgate Total tish pastasi va cho‘tkasi xaridi; aksiya muddati 2026-yil 5-oktabr – 5-noyabr.",
        "Покупка пасты Colgate Total и щётки Colgate в Korzinka; сроки акции: 5 октября – 5 ноября 2026 года.",
    ),
    "Enrollment discount for reservations by 24 July 2023. The post gives no discount amount.": (
        "2023-yil 24-iyulgacha joy band qilganlar uchun chegirma; aniq foiz ko‘rsatilmagan.",
        "Скидка при бронировании места до 24 июля 2023 года; размер скидки в посте не указан.",
    ),
    "Historical AZIMCHIK code for starting bonuses; current availability is not verified.": (
        "Boshlang‘ich bonuslar uchun AZIMCHIK promokodi; hozirgi amal qilishi tekshirilmagan.",
        "Исторический промокод AZIMCHIK на стартовые бонусы; текущая актуальность не проверялась.",
    ),
    "The bio quoted 99,000 UZS on the review date.": (
        "Tekshiruv sanasida profil tavsifida 99 000 so‘m narx ko‘rsatilgan.",
        "На дату проверки в описании профиля была указана цена 99 000 сум.",
    ),
    "The courses are described as free while the platform is in testing.": (
        "Platforma sinov bosqichida bo‘lgani uchun kurslar bepul ekani aytilgan.",
        "Указано, что на этапе тестирования платформы курсы бесплатны.",
    ),
    "The invitation link is described as providing a 15% discount.": (
        "Taklif havolasi orqali 15% chegirma berilishi ko‘rsatilgan.",
        "Указано, что пригласительная ссылка даёт скидку 15%.",
    ),
    "The post advertises a 30% discount when buying five or more tickets.": (
        "Postda 5 va undan ortiq chipta xaridiga 30% chegirma e’lon qilingan.",
        "В посте указана скидка 30% при покупке от пяти билетов.",
    ),
    "The post advertises a 70% course discount.": (
        "Postda kurslarga 70% chegirma e’lon qilingan.",
        "В посте указана скидка 70% на курсы.",
    ),
    "The post describes a 15,000 UZS discount and says the code can be used three times.": (
        "Postda 15 000 so‘m chegirma va koddan 3 marta foydalanish mumkinligi aytilgan.",
        "В посте указана скидка 15 000 сум и возможность использовать код трижды.",
    ),
    "The post describes a 30% first-order discount for new users.": (
        "Yangi foydalanuvchilar uchun birinchi buyurtmaga 30% chegirma ko‘rsatilgan.",
        "Указана скидка 30% на первый заказ для новых пользователей.",
    ),
    "The post describes a monthly subscription price of 80,000 UZS.": (
        "Postda oylik abonent to‘lovi 80 000 so‘m ekani ko‘rsatilgan.",
        "В посте указана ежемесячная абонентская плата 80 000 сум.",
    ),
    "The post describes a year of unlimited 5G with a qualifying smartphone purchase.": (
        "Postda smartfon xaridi bilan 1 yil cheksiz 5G berilishi ko‘rsatilgan.",
        "В посте указан год безлимитного 5G при покупке смартфона по акции.",
    ),
    "The post describes free participation and registration through 15 October 2026.": (
        "Ishtirok bepul ekani va ro‘yxatdan o‘tish 2026-yil 15-oktabrgacha davom etishi aytilgan.",
        "Указано бесплатное участие и регистрация до 15 октября 2026 года.",
    ),
    "The post gives a registration deadline of 11 October 2026.": (
        "Postda ro‘yxatdan o‘tish muddati 2026-yil 11-oktabrgacha deb ko‘rsatilgan.",
        "В посте указан срок регистрации до 11 октября 2026 года.",
    ),
    "The post gives an application deadline of 10 November 2026.": (
        "Postda hujjat topshirish muddati 2026-yil 10-noyabrgacha deb ko‘rsatilgan.",
        "В посте указан срок подачи заявок до 10 ноября 2026 года.",
    ),
    "The post states an eligible-transaction threshold of 100,000 UZS.": (
        "Postda aksiyada qatnashish uchun kamida 100 000 so‘mlik to‘lov sharti ko‘rsatilgan.",
        "В посте указано условие участия — операция от 100 000 сум.",
    ),
    "Writing Texnoplov in the application is described as providing a 50% course discount.": (
        "Arizada «Texnoplov» deb yozish kurs narxiga 50% chegirma berishi ko‘rsatilgan.",
        "Указано, что упоминание «Texnoplov» в заявке даёт скидку 50% на курс.",
    ),
    "Promo codes 006C8-TANISH and 006B0-TANISH for a 20,000 UZS discount on Uzum Market partner shops.": (
        "Uzum Market do‘konlari uchun 20 000 so‘mlik 006C8-TANISH va 006B0-TANISH promokodlari.",
        "Промокоды 006C8-TANISH и 006B0-TANISH на скидку 20 000 сум в магазинах на Uzum Market.",
    ),
}

# Exact translations for common source locators.
LOCATOR_EXACT: dict[str, tuple[str, str]] = {
    "Public channel post · message text": (
        "Ochiq kanal posti · post matni",
        "Публичный пост канала · текст сообщения",
    ),
    "Public channel description · advertising contact": (
        "Ochiq kanal tavsifi · reklama bo‘yicha aloqa",
        "Описание публичного канала · контакт для рекламы",
    ),
    "Partners section linked from the website navigation": (
        "Rasmiy sayt navigatsiyasidagi «Hamkorlarimiz» bo‘limi",
        "Раздел «Партнёры» на официальном сайте",
    ),
    "Portfolio · Prior brand promotions": (
        "Agentlik portfoliosi · avvalgi brend targ‘ibotlari",
        "Портфолио агентства · прошлые рекламные интеграции",
    ),
    "Embedded YouTube preview · episode credits and sponsor invitation": (
        "YouTube video havolasi · ishtirokchilar va homiy taklifi",
        "Превью видео YouTube · титры выпуска и упоминание спонсора",
    ),
    "Course page · Contributor credits": (
        "Kurs sahifasi · mualliflar va ishtirokchilar ro‘yxati",
        "Страница курса · список авторов и участников",
    ),
    "Description · Partner credits": (
        "Video tavsifi · hamkorlar ro‘yxati",
        "Описание видео · список партнёров",
    ),
    "Episode description · Sponsor and partner credits": (
        "Ko‘rsatuv tavsifi · homiy va hamkorlar ro‘yxati",
        "Описание выпуска · список спонсоров и партнёров",
    ),
    "Publisher video description · named participants or partners": (
        "Video tavsifi · ko‘rsatilgan ishtirokchilar va hamkorlar",
        "Описание видео · указанные участники и партнёры",
    ),
    "Published category winners for TEHNIKUM Bloggers Awards 2025": (
        "TEHNIKUM Bloggers Awards 2025 nominatsiya g‘oliblari ro‘yxati",
        "Опубликованный список лауреатов TEHNIKUM Bloggers Awards 2025",
    ),
    "Page 1 · sections 1.4 and 1.6.1": (
        "1-sahifa · 1.4 va 1.6.1-bandlar",
        "Стр. 1 · пункты 1.4 и 1.6.1",
    ),
    "Page 12 · influencer collaboration slide": (
        "12-sahifa · blogerlar bilan hamkorlik slaydi",
        "Стр. 12 · слайд о сотрудничестве с блогерами",
    ),
    "Page 3 · Named ambassadors": (
        "3-sahifa · ko‘rsatilgan ambassadorlar",
        "Стр. 3 · указанные амбассадоры",
    ),
    "Page 7 · Instagram integration": (
        "7-sahifa · Instagram integratsiyasi",
        "Стр. 7 · интеграция в Instagram",
    ),
    "Page 8 · Instagram integration": (
        "8-sahifa · Instagram integratsiyasi",
        "Стр. 8 · интеграция в Instagram",
    ),
    "Profile bio · Ambassador association": (
        "Profil tavsifi (bio) · ambassadorlik qaydi",
        "Описание профиля (био) · указание амбассадорства",
    ),
    "Profile bio · Course offer and linked bot": (
        "Profil tavsifi (bio) · kurs taklifi va bot havolasi",
        "Описание профиля (био) · предложение курса и ссылка на бот",
    ),
    "Profile bio · Traveling w/ @asialuxe.travel": (
        "Profil tavsifi (bio) · @asialuxe.travel bilan sayohat qaydi",
        "Описание профиля (био) · отметка «Traveling w/ @asialuxe.travel»",
    ),
    "Profile bio · @anar_fresh": (
        "Profil tavsifi (bio) · @anar_fresh havolasi",
        "Описание профиля (био) · ссылка на @anar_fresh",
    ),
    "Channel description · Prodakshn online course and registration link": (
        "Kanal tavsifi · Prodakshn onlayn kursi va ro‘yxatdan o‘tish havolasi",
        "Описание канала · онлайн-курс Prodakshn и ссылка на регистрацию",
    ),
    "Co-author header · Caption and purchase invitation": (
        "Hammualliflar satri · post izohi va xaridga chaqiriq",
        "Строка соавторов · подпись и призыв к покупке",
    ),
    "Co-author header · Caption · AI content label": (
        "Hammualliflar satri · post izohi · AI kontent belgisi",
        "Строка соавторов · подпись · пометка ИИ-контента",
    ),
    "Caption · App name and download invitation": (
        "Post izohi · ilova nomi va yuklab olishga chaqiriq",
        "Подпись к посту · название приложения и призыв скачать",
    ),
    "Campaign announcement · Brazil video credit": (
        "Kampaniya e’loni · Braziliya videosidagi ishtirok",
        "Анонс кампании · упоминание в ролике о Бразилии",
    ),
    "Campaign announcement · Linked collaboration": (
        "Kampaniya e’loni · bog‘langan hamkorlik",
        "Анонс кампании · ссылка на коллаборацию",
    ),
    "Campaign release · Giveaway hosts and ambassadors": (
        "Press-reliz · aksiya boshlovchilari va ambassadorlari",
        "Пресс-релиз · ведущие и амбассадоры кампании",
    ),
    "Activity · Collaboration with Asal Saparbaeva (Littos)": (
        "Faollik posti · Asal Saparbaeva (Littos) bilan hamkorlik",
        "Публикация в ленте · сотрудничество с Асаль Сапарбаевой (Littos)",
    ),
    "Festival coverage · Named Infinix ambassador": (
        "Festival maqolasi · Infinix ambassadori sifatida ko‘rsatilgan",
        "Репортаж с фестиваля · указан как амбассадор Infinix",
    ),
    "Launch report · Named ambassador": (
        "Taqdimot maqolasi · brend ambassadori sifatida ko‘rsatilgan",
        "Статья о запуске · указан как амбассадор бренда",
    ),
    "Founder interview · Team and launch": (
        "Asoschi intervyusi · jamoa va ishga tushirish",
        "Интервью с основателем · команда и запуск",
    ),
    "First paragraph identifying GŌSHT Group founder · Iminov interview below": (
        "Maqola boshi · GŌSHT Group asoschisi sifatida tanishtirish",
        "Первый абзац статьи · представление основателя GŌSHT Group",
    ),
    "Introduction to the interview with Jahongir Latipov · MORZH founder credit": (
        "Jahongir Latipov bilan intervyu kirish qismi · MORZH asoschisi qaydi",
        "Вступление к интервью с Джахонгиром Латиповым · указание основателя MORZH",
    ),
    "Advertising article · Speaker bio under Jahongir Latipov, LATMEDIA bullet": (
        "Reklama maqolasi · Jahongir Latipov tarjimai holida LATMEDIA qaydi",
        "Рекламная статья · биография Джахонгира Латипова, пункт о LATMEDIA",
    ),
    "Kia Uzbekistan entry · Achievements for 2022, ambassador sentence": (
        "Kia Uzbekistan arizasi · 2022-yil natijalari va ambassador qaydi",
        "Заявка Kia Uzbekistan · итоги 2022 года, строка об амбассадоре",
    ),
    "Opening campaign paragraph naming mitti.me · Advertising label at end": (
        "Maqola boshida mitti.me nomi · oxirida reklama belgisi",
        "Вводный абзац с упоминанием mitti.me · пометка рекламы в конце",
    ),
    "Opening festival paragraphs · Jahongir named as showrunner · Advertising label at end": (
        "Maqola boshi · Jahongir shouranner sifatida ko‘rsatilgan · reklama belgisi",
        "Вводные абзацы · Джахонгир указан шоураннером · пометка рекламы в конце",
    ),
    "Paragraph naming Jahongir Xo‘jayev before his comments about selecting winners": (
        "G‘oliblarni aniqlash haqidagi qismda Jahongir Xo‘jayev nomi",
        "Абзац с упоминанием Джахонгира Ходжаева перед комментарием о выборе победителей",
    ),
    "Solution · Heroes · Azam Qahramoniy, Power of Curiosity": (
        "Keys bo‘limi · qahramonlar · Azam Qahramoniy",
        "Раздел кейса · герои · Азам Кахрамоний",
    ),
    "Solution · Project ambassador": (
        "Keys bo‘limi · loyiha ambassadori",
        "Раздел кейса · амбассадор проекта",
    ),
    "Englifyga kim qachon asos solgan · Teacher Azam founder listing": (
        "«Englify’ga kim qachon asos solgan» bo‘limi · Teacher Azam asoschi sifatida",
        "Раздел об основании Englify · Teacher Azam указан основателем",
    ),
    "Post 126999 · Branch opening host": (
        "126999-post · filial ochilishi boshlovchisi",
        "Пост №126999 · ведущий открытия филиала",
    ),
    "Post text": (
        "Post matni",
        "Текст публикации",
    ),
}

_POST_MSG_RE = re.compile(r"^Public channel post (\d+) · message text$", re.I)
_BIO_AMB_RE = re.compile(r"^Profile bio · Ambassador list · (@[\w.]+)$", re.I)
_BIO_FOUNDER_RE = re.compile(r"^Profile bio · founder label and (@[\w.]+)$", re.I)
_AUTHOR_HEADER_RE = re.compile(r"^(?:Post )?[Aa]uthor header · (@[\w.]+) and (@[\w.]+)$")
_POST_CAPTION_NAMES_RE = re.compile(r"^Post (\d+) · Caption names ([\w.]+) and links the episode$")
_EXPANDED_COLLAB_RE = re.compile(r"^Expanded Collaborators list: ([\w.]+); publication footer$")


def localized_specialty(profile, locale: str) -> str:
    """Return creator specialty localized for uz/ru/en."""
    slug = getattr(profile, "slug", "") or ""
    raw = getattr(profile, "specialty", "") or ""
    if locale in ("uz", "ru") and slug in CREATOR_SPECIALTIES:
        return CREATOR_SPECIALTIES[slug][0 if locale == "uz" else 1]
    return raw


def localized_risk_summary(target, locale: str) -> str:
    """Return watchlisted risk summary localized for uz/ru/en."""
    slug = getattr(target, "slug", "") or ""
    raw = getattr(target, "risk_summary", "") or ""
    if not raw:
        return ""
    if locale in ("uz", "ru") and slug in TARGET_RISK_SUMMARIES:
        return TARGET_RISK_SUMMARIES[slug][0 if locale == "uz" else 1]
    return raw


def localized_offer(raw_offer: str, locale: str) -> str:
    """Return documented commercial offer text localized for uz/ru/en."""
    text = (raw_offer or "").strip()
    if not text or locale == "en":
        return text
    hit = OFFER_TRANSLATIONS.get(text)
    if hit:
        return hit[0 if locale == "uz" else 1]
    return text


def localized_disclosure(raw_disclosure: str, locale: str) -> str:
    """Localize editorial parentheticals on disclosure strings without altering verbatim ad tags."""
    text = (raw_disclosure or "").strip()
    if not text or locale == "en":
        return text
    if locale == "uz":
        return text.replace("(publisher article)", "(nashr maqolasi)")
    if locale == "ru":
        return text.replace("(publisher article)", "(статья издания)")
    return text


def localized_locator(raw_locator: str, locale: str) -> str:
    """Return localized source locator for record receipt pages."""
    text = (raw_locator or "").strip()
    if not text or locale == "en":
        return text
    exact = LOCATOR_EXACT.get(text)
    if exact:
        return exact[0 if locale == "uz" else 1]

    m = _POST_MSG_RE.match(text)
    if m:
        num = m.group(1)
        return f"Ochiq kanal posti #{num} · post matni" if locale == "uz" else f"Публичный пост канала №{num} · текст сообщения"

    m = _BIO_AMB_RE.match(text)
    if m:
        h = m.group(1)
        return f"Profil tavsifi (bio) · ambassadorlar ro‘yxati · {h}" if locale == "uz" else f"Описание профиля (био) · список амбассадоров · {h}"

    m = _BIO_FOUNDER_RE.match(text)
    if m:
        h = m.group(1)
        return f"Profil tavsifi (bio) · asoschi belgisi va {h}" if locale == "uz" else f"Описание профиля (био) · пометка основателя и {h}"

    m = _AUTHOR_HEADER_RE.match(text)
    if m:
        a, b = m.groups()
        return f"Hammualliflar satri · {a} va {b}" if locale == "uz" else f"Строка соавторов · {a} и {b}"

    m = _POST_CAPTION_NAMES_RE.match(text)
    if m:
        num, who = m.groups()
        return f"{num}-post · izohda {who} va ko‘rsatuv havolasi ko‘rsatilgan" if locale == "uz" else f"Пост №{num} · в подписи указан {who} и ссылка на выпуск"

    m = _EXPANDED_COLLAB_RE.match(text)
    if m:
        who = m.group(1)
        return f"Hammualliflar ro‘yxati: {who}; post sanasi" if locale == "uz" else f"Список соавторов: {who}; дата публикации"

    # Pattern translations for remaining bespoke locators
    if text.startswith("Archived message 14936"):
        return "Arxivlangan 14936-post · video izohidagi jamoa ro‘yxati va Asialuxe chaqirig‘i" if locale == "uz" else "Архивный пост №14936 · список команды в подписи и призыв к Asialuxe"
    if text.startswith("Archived message 3127"):
        return "Arxivlangan 3127-post · 40-do‘kon ochilishi hisobotida maxsus mehmon qaydi" if locale == "uz" else "Архивный пост №3127 · отчёт об открытии 40-го магазина, упоминание специального гостя"
    if text.startswith("Article dated 30 May 2024"):
        return "2024-yil 30-maydagi maqola · dili.me va Alanya targ‘ibot safari haqidagi band" if locale == "uz" else "Статья от 30 мая 2024 года · абзац о dili.me и промо-поездке в Аланью"
    if text.startswith("13 September 2025 · Message 1363"):
        return "2025-yil 13-sentabr · 1363-post · YouTube video havolasi va Aviasales taklifi" if locale == "uz" else "13 сентября 2025 · пост №1363 · превью YouTube-видео и призыв к Aviasales"
    if text.startswith("4 October 2025 · Message 1368"):
        return "2025-yil 4-oktabr · 1368-post · YouTube video havolasi va Click TV taklifi" if locale == "uz" else "4 октября 2025 · пост №1368 · превью YouTube-видео и призыв подписаться на Click TV"
    if text.startswith("3 March 2024 · Forwarded from Smartlife"):
        return "2024-yil 3-mart · Smartlife Namangan kanalidan uzatilgan · ochilish boshlovchisi" if locale == "uz" else "3 марта 2024 · переслано из Smartlife Namangan · ведущий открытия и конкурс"
    if text.startswith("Caption: 345 mist"):
        return "Post izohi: 345 mist, @dr.althea_cis, #reklama belgisi" if locale == "uz" else "Подпись к посту: 345 mist, @dr.althea_cis, хэштег #reklama"
    if text.startswith("Caption: 5-Noyabr Itvda Premyera"):
        return "Post izohi: 5-noyabr iTV’da premyera va hammualliflar ro‘yxati" if locale == "uz" else "Подпись к посту: премьера на iTV 5 ноября и список соавторов"
    if text.startswith("Caption: BLACK RUSSIA"):
        return "Post izohi: BLACK RUSSIA yuklab olish taklifi va AZIMCHIK promokodi" if locale == "uz" else "Подпись к посту: призыв скачать BLACK RUSSIA и промокод AZIMCHIK"
    if text.startswith("Co-author header; One23 caption"):
        return "Hammualliflar satri va ONE23 post izohi" if locale == "uz" else "Строка соавторов и подпись к ролику ONE23"
    if text.startswith("Post 1682"):
        return "1682-post · izohda mominlive.1, Tez QR namoyishi va sinab ko‘rishga chaqiriq" if locale == "uz" else "Пост №1682 · ссылка на mominlive.1, демонстрация Tez QR и призыв попробовать"
    if text.startswith("Post 458"):
        return "458-post · video izohida aromaparfum.uz va mominlive.1 ko‘rsatilgan" if locale == "uz" else "Пост №458 · в подписи указаны aromaparfum.uz и mominlive.1"
    return text


def localized_source_title(raw_title: str, locale: str) -> str:
    """Localize profile and record source titles cleanly."""
    text = (raw_title or "").strip()
    if not text or locale == "en":
        return text
    replacements = {
        "uz": [
            (" · Public Telegram channel", " · Ochiq Telegram kanali"),
            (" · YouTube channel", " · YouTube kanali"),
            (" · Creator website", " · Muallif rasmiy sayti"),
            (" · Telegram post ", " · Telegram posti #"),
            (" · Telegram offer", " · Telegram taklifi"),
            (" · Instagram profile", " · Instagram profili"),
            (" · Uzbekistan Instagram audience list", " · O‘zbekiston Instagram auditoriyasi ro‘yxati"),
            (" · Uzbekistan creator selection", " · O‘zbekiston blogerlari ro‘yxati"),
            (" · Creator catalog", " · Blogerlar katalogi"),
            (" · Tashkent creator profiles", " · Toshkent blogerlari profillari"),
            (" · Artist profile and Instagram link", " · Ijodkor profili va Instagram havolasi"),
            (" · YouTube description and Instagram link", " · YouTube tavsifi va Instagram havolasi"),
            (" · Creator video with Instagram link", " · Video tavsifidagi Instagram havolasi"),
            (" · Published Instagram account listing", " · Ochiq Instagram akkaunt ro‘yxati"),
            (" · Published Instagram attribution", " · Nashrdagi Instagram havolasi"),
            ("NRG-BI campaign deck · Named Instagram integrations", "NRG-BI kampaniya taqdimoti · Instagram integratsiyalari"),
            ("NRG-BI campaign deck · Named Instagram integration", "NRG-BI kampaniya taqdimoti · Instagram integratsiyasi"),
            (" · Our partners", " · Hamkorlarimiz bo‘limi"),
            (" · Video announcement", " · Video e’loni"),
            (" · Tourism-promotion announcement", " · Turizm targ‘iboti e’loni"),
            (" · Family-travel creative", " · Oilaviy sayohat videosi"),
            (" · AQILVOY announcement", " · AQILVOY e’loni"),
            (" · Nima yeymiz? episode", " · «Nima yeymiz?» soni"),
            (" · Nima yeymiz? final", " · «Nima yeymiz?» finali"),
            ("Youtube · ", "YouTube · "),
        ],
        "ru": [
            (" · Public Telegram channel", " · Публичный Telegram-канал"),
            (" · YouTube channel", " · YouTube-канал"),
            (" · Creator website", " · Официальный сайт автора"),
            (" · Telegram post ", " · Пост в Telegram №"),
            (" · Telegram offer", " · Предложение в Telegram"),
            (" · Instagram profile", " · Профиль Instagram"),
            (" · Uzbekistan Instagram audience list", " · Рейтинг Instagram-аудитории Узбекистана"),
            (" · Uzbekistan creator selection", " · Подборка блогеров Узбекистана"),
            (" · Creator catalog", " · Каталог блогеров"),
            (" · Tashkent creator profiles", " · Профили блогеров Ташкента"),
            (" · Artist profile and Instagram link", " · Профиль артиста и ссылка на Instagram"),
            (" · YouTube description and Instagram link", " · Описание YouTube и ссылка на Instagram"),
            (" · Creator video with Instagram link", " · Видео автора со ссылкой на Instagram"),
            (" · Published Instagram account listing", " · Публичный список Instagram-аккаунтов"),
            (" · Published Instagram attribution", " · Публикация со ссылкой на Instagram"),
            ("NRG-BI campaign deck · Named Instagram integrations", "Презентация кампании NRG-BI · интеграции в Instagram"),
            ("NRG-BI campaign deck · Named Instagram integration", "Презентация кампании NRG-BI · интеграция в Instagram"),
            (" · Our partners", " · Раздел «Партнёры»"),
            (" · Video announcement", " · Анонс видео"),
            (" · Tourism-promotion announcement", " · Сообщение о туристической кампании"),
            (" · Family-travel creative", " · Видео семейного путешествия"),
            (" · AQILVOY announcement", " · Анонс выпуска AQILVOY"),
            (" · Nima yeymiz? episode", " · Выпуск «Nima yeymiz?»"),
            (" · Nima yeymiz? final", " · Финал «Nima yeymiz?»"),
            ("Youtube · ", "YouTube · "),
        ],
    }
    out = text
    for old, new in replacements.get(locale, []):
        out = out.replace(old, new)
    return out


def localized_review_note(raw_note: str, locale: str) -> str:
    """Return a concise, accurate Uzbek/Russian translation for account review scope notes."""
    text = (raw_note or "").strip()
    if not text or locale == "en":
        return text

    if text.startswith("Checked one public caption or credit."):
        rest = text[len("Checked one public caption or credit."):].strip()
        undated = rest.endswith("Publication date unavailable.")
        core = rest.removesuffix("Publication date unavailable.").strip().rstrip(".")
        loc = localized_locator(core, locale)
        if locale == "uz":
            tail = " E’lon sanasi manbada ko‘rsatilmagan." if undated else ""
            return f"Bitta ochiq post yoki izoh tekshirildi: {loc}.{tail}"
        tail = " Дата публикации не указана." if undated else ""
        return f"Проверена одна публичная публикация или подпись: {loc}.{tail}"

    if text.startswith("Read the named role in one brand post."):
        core = text[len("Read the named role in one brand post."):].strip()
        loc = localized_locator(core, locale)
        if locale == "uz":
            return f"Brend postidagi ishtirok tekshirildi: {loc}."
        return f"Проверена указанная роль в публикации бренда: {loc}."

    if text == "Checked the named role in this source. The scope covers this page only.":
        return (
            "Ushbu manbada ko‘rsatilgan rol tekshirildi. Qamrov faqat shu sahifa bilan cheklanadi."
            if locale == "uz"
            else "Проверена роль, указанная в этом источнике. Проверка охватывает только данную страницу."
        )

    if text == "Read the named role on the page. Its publication day is unknown.":
        return (
            "Sahifadagi rol qaydi tekshirildi. Aniq e’lon sanasi ko‘rsatilmagan."
            if locale == "uz"
            else "Проверена запись о роли на странице. Точная дата публикации неизвестна."
        )

    if text.startswith("Public library resolved @"):
        handle = text.split("@", 1)[1].split()[0]
        if locale == "uz":
            return f"Meta ochiq kutubxonasida @{handle} tekshirildi; ushbu davrda rasmiy hamkorlik belgili post topilmadi."
        return f"В публичной библиотеке Meta проверен @{handle}; за этот период постов с пометкой партнёрства не найдено."

    if "co-founder roles" in text:
        return (
            "Ochiq profil tavsifidagi hamasoschilik qaydi o‘qildi. Yuridik ulushlar alohida hujjat talab qiladi; postlar tarixi hali to‘liq tekshirilmagan."
            if locale == "uz"
            else "Проверено указание сооснователя в описании профиля. Юридические доли требуют отдельных документов; история постов не проверена полностью."
        )

    if "ambassador" in text.lower() or "founder bio" in text.lower() or "CEO references" in text:
        return (
            "Ochiq profil tavsifi va tanlangan so‘nggi postlar tekshirildi. Eski postlar va barcha videolar hali to‘liq ko‘rib chiqilmagan."
            if locale == "uz"
            else "Проверены открытое описание профиля и выбранные недавние публикации. Более ранние посты и видео ещё не проверены полностью."
        )

    if "advertising bios" in text or "advertising account" in text or "primary bio links back" in text:
        return (
            "Asosiy va reklama akkaunti tavsiflari hamda tanlangan postlar tekshirildi. To‘liq arxiv va videolar hali ko‘rib chiqilmagan."
            if locale == "uz"
            else "Проверены описания основного и рекламного аккаунтов и выбранные посты. Полный архив и видео не проверялись."
        )

    if "selected captions" in text.lower() or "captions checked" in text.lower() or "captions/co-author" in text.lower():
        return (
            "Tanlangan post izohlari va hammualliflar qatori tekshirildi. Video/audio va to‘liq tarix hali ko‘rib chiqilmagan."
            if locale == "uz"
            else "Проверены выбранные подписи к постам и строки соавторов. Видео, аудио и полная история ещё не проверены."
        )

    return (
        "Ochiq profil tavsifi va tanlangan postlar tekshirildi. Qolgan postlar va video arxivi hali to‘liq tekshirilmagan."
        if locale == "uz"
        else "Проверены открытый профиль и выбранные публикации. Остальные посты и видеоархив ещё не проверены полностью."
    )
