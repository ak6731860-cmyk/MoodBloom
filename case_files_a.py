"""Mystery Club — extra case files, batch A (16 cases). Same rules as case_files.py."""


def C(title, level, story, suspects, clues, culprit, solution):
    return {"title": title, "level": level, "story": story, "suspects": suspects, "clues": clues,
            "culprit": culprit, "solution": solution}


CASES_A = [
    C("Dhaba Ka Gayab Galla", "easy",
      "Highway ke dhaba par raat 11:30 se 11:50 ke beech peeche ke cabin me rakha galla (cash box) gayab ho gaya. "
      "Cabin ka back-door 11:35 par khula tha.",
      [("Chhotu", "waiter", "Main tandoor par lagataar roti bana raha tha."),
       ("Pappi", "cook", "Main pichhe bartan maanj rahi thi."),
       ("Gurmeet", "trucker", "Main 11 baje se apne truck me so raha tha."),
       ("Lakhan", "malik ka bhai", "Main bill counter par baitha tha.")],
      ["Cabin ka back-door chime 11:35 par baja.",
       "Tandoor ke saamne baithe teen customers: Chhotu ek minute bhi nahi hata, orders lagataar aa rahe the.",
       "Wash-area ka paani meter 11:30 se 12:00 lagataar chalta raha — Pappi bartan hi maanj rahi thi.",
       "Counter ka POS: Lakhan ne 11:25 se 11:55 tak har 3-4 minute me bill banaya.",
       "Back-door ke paas truck ki number-plate wali ek keychain mili, aur truck ke paas se cabin tak kichad ke bhaari boots ke nishaan."],
      2,
      "Chhotu, Pappi aur Lakhan ka alibi pakka hai (customers, paani meter, POS). Cabin ke darwaze ke paas Gurmeet ke truck "
      "ki keychain aur boots ke nishaan mile — 'main so raha tha' bayan jhootha hai."),

    C("Club Ka Gayab Autograph Bat", "easy",
      "Cricket club ke trophy room se ek mashhoor khiladi ka sign kiya hua bat gayab hai. Room ka card-lock 8:12 pm par khula "
      "aur 8:20 par band hua.",
      [("Coach Rathod", "head coach", "Main 8 se 9 baje tak video call par tha."),
       ("Bhura", "groundsman", "Main roller se pitch bana raha tha."),
       ("Vikram", "captain", "Main nets me bowling machine sambhal raha tha."),
       ("Ayush", "junior player", "Main to 7 baje hi ghar chala gaya tha.")],
      ["Lock log: 8:12 pm par room khula, 8:20 par band.",
       "Coach ki video-call recording 8:00 se 9:00 tak lagataar chali, background me unka apna kamra.",
       "Roller ke GPS tracker ke hisaab se wo 8:00 se 8:40 tak pitch par hi chalta raha.",
       "Nets ke CCTV me Vikram 8:05 se 8:35 tak bowling machine ke saath dikha.",
       "Gate register me Ayush ka '7:00 pm out' kisi aur ki handwriting me likha hai, aur pavilion ki seedhiyon par 8:10 par chalk-bhare sneakers ke nishaan hain."],
      3,
      "Chori 8:12-8:20 ke beech hui. Coach (recording), Bhura (GPS) aur Vikram (CCTV) wahan the hi nahi. Ayush ne dost se "
      "'out' entry likhwayi thi aur uske chalk wale sneakers ke nishaan pavilion me mile."),

    C("Staff-Room Ki Mithai", "easy",
      "Diwali par staff-room ka mithai ka dabba recess me 11:00 se 11:15 ke beech gayab ho gaya.",
      [("PT Sir", "sports teacher", "Main ground me bachchon ki line laga raha tha."),
       ("Kamla", "peon", "Main classes me diary baant rahi thi."),
       ("Library Madam", "librarian", "Main library me register bhar rahi thi."),
       ("Raju", "canteen helper", "Main canteen me samose tal raha tha.")],
      ["Dabba recess me, 11:00 se 11:15 ke beech gayab hua; staff-room ka darwaza recess me khula rehta hai.",
       "Ground ke CCTV me PT Sir 10:55 se 11:20 tak bachchon ki line lagate dikhe.",
       "Teen classes ki diary par Kamla ke signature 11:02, 11:06 aur 11:11 ke hain.",
       "Canteen me 40 bachche line me the aur sabne Raju ko samose tal te dekha.",
       "Library ka darwaza 11:00-11:15 me band mila, aur Library Madam ke pallu par chaashni ka chipchipa daag mila."],
      2,
      "PT Sir (CCTV), Kamla (signatures) aur Raju (40 gawah) ka alibi pakka hai. Library band thi, yaani Library Madam wahan "
      "nahi thi, aur unke pallu par mithai ki chaashni ka daag laga mila."),

    C("Mithai Ki Dukaan Ki Kaju Katli", "easy",
      "Subah ek bade order ki kaju katli ki tray dukaan ke peeche ke gudaam se gayab ho gayi. Gudaam ki chabi do jagah rehti hai: "
      "malik ke paas aur counter ki draw me.",
      [("Malik Seth", "dukaan ke malik", "Mere paas chabi thi, main subah bank gaya tha."),
       ("Munna", "halwai", "Main subah se bhatti par kadhai ghot raha tha."),
       ("Sonal", "cashier", "Main counter par thi, chabi draw me hi thi."),
       ("Babloo", "delivery boy", "Main order dene ghar-ghar gaya tha.")],
      ["Gudaam ka taala chabi se hi khula; draw ki chabi mil gayi par thodi der ke liye gayab thi.",
       "Bank ki queue token aur CCTV: Malik Seth subah 9:30 se 10:45 tak bank me the.",
       "Bhatti ke saamne baithe teen karigaron ne kaha Munna ek pal bhi nahi hata.",
       "Counter ke camera me Sonal poore waqt counter par dikhi, draw ko haath tak nahi lagaya.",
       "Babloo ke delivery app me us waqt koi order 'assigned' hi nahi tha, aur uske haath ki ungliyon par kaju ka chhilka laga mila."],
      3,
      "Malik (bank), Munna (karigar) aur Sonal (camera) ka alibi sahi hai. Babloo ne 'delivery par tha' kaha par app me koi "
      "order nahi tha, aur kaju ka chhilka uske haath par mila."),

    C("Mele Ka Gayab Ticket Box", "easy",
      "Mele ke jhoole ka ticket-box (din bhar ki kamai) raat 9:00 se 9:10 ke beech gayab hua. Box counter ke neeche rakha tha.",
      [("Pyare", "jhoole ka operator", "Main jhoola chala raha tha, ruk nahi sakta tha."),
       ("Radha", "ticket seller", "Main ticket khidki par kharidne walon ko dekh rahi thi."),
       ("Sheru", "guard", "Main gate par line sambhal raha tha."),
       ("Inder", "chai wala", "Main bas ek minute box ke paas se gaya tha chai dene.")],
      ["Box 9:00 se 9:10 ke beech gayab hua; counter ke neeche ka parda hatta hua mila.",
       "Jhoole ki machine ka log: 9:00 se 9:12 tak lagataar ghoomta raha; rukne par alarm bajta — operator machine chhod nahi sakta.",
       "Khidki ke saamne kharidne walon ki line me 9:00-9:10 koi khaali pal nahi tha; Radha ne har ticket ki parchi kaati.",
       "Gate ke saamne 60 logon ki line thi aur Sheru ka pehchaan-patra scan har minute hua.",
       "Inder ne kaha 'sirf ek minute' gaya, par chai ke thele ka stove 9:00 se 9:12 tak bujha hua tha."],
      3,
      "Pyare (machine log), Radha (line) aur Sheru (scan log) ka alibi pakka hai. Inder ne 'chai dene gaya' kaha, par uska "
      "stove us dauran bujha tha — wo chai bana hi nahi raha tha; wo box ke paas gaya tha."),

    C("Photo Studio Ki Hard Disk", "easy",
      "Photo studio ki ek shaadi ki saari photos wali hard disk Friday shaam 6 se 7 baje ke beech almari se gayab ho gayi.",
      [("Tarun", "photographer", "Main 6 se 7 ek shoot par bahar tha."),
       ("Neha", "editor", "Main apni desk par editing kar rahi thi."),
       ("Faizan", "assistant", "Main chai lene gaya tha, 5 minute me aa gaya."),
       ("Mr. Gupta", "studio malik", "Main dukaan ke bahar paan ki dukaan par tha.")],
      ["Almari ka taala sahi chabi se khula; hard disk 6 se 7 ke beech gayi.",
       "Shoot ke client ne 6:10 se 7:05 tak Tarun ke saath photos bheji, geo-tag bhi saath me.",
       "Neha ke editing software ka auto-save log har 5 minute me update hua, 6 se 7 tak lagataar.",
       "Paan ki dukaan ke bill me Mr. Gupta ne 6:15 par paan liya, aur wo wahin kai logon se baat karte dikhe — par wahan se studio ka darwaza nazar aata hai, aur unhone use khulta nahi dekha.",
       "Chai wali dukaan ka bill 6:08 ka hai, par Faizan studio ke CCTV me 6:20 par almari ke paas dikha aur uske haath me bada sa bag tha."],
      2,
      "Tarun (geo-tag), Neha (auto-save) aur Mr. Gupta (bill + gawah) ka alibi theek hai. Faizan ne 'chai le kar 5 minute me "
      "aaya' kaha, par CCTV me 6:20 par wo almari ke paas bag ke saath dikha."),

    C("Sone Ki Angoothi Ki Adla-Badli", "medium",
      "Sarafa bazaar ki ek dukaan me ek customer ne asli sone ki angoothi ka tray dekha. Jaane ke baad pata chala ki tray ki ek "
      "asli angoothi nakli se badal di gayi. Tray sirf 4:15 se 4:25 ke beech customer ke saamne khula tha.",
      [("Ramesh", "salesman", "Maine customer ko tray diya aur poore waqt uske saamne khada raha."),
       ("Sheetal", "cashier", "Main bill bana rahi thi, tray ko haath nahi lagaya."),
       ("Customer Mr. Anand", "grahak", "Maine sirf angoothiyan pehen kar dekhin aur wapas rakh din."),
       ("Hari", "karigar", "Main peeche workshop me polish kar raha tha.")],
      ["Nakli angoothi pital ki thi aur uspar halka sa asli jaisa polish tha — kisi ne polish karke use asli jaisa banaya.",
       "Bill ke time-stamp: Sheetal ne 4:12 se 4:30 tak ek lamba bill banaya; camera me uski nazar screen par hi rahi.",
       "Workshop ke polish machine ka log: Hari ne 4:00 se 4:40 tak machine band nahi ki — wo uske paas hi tha.",
       "Mr. Anand ke haath me camera ke 360° view me bas ek angoothi pehenne ka scene hai, aur tray 4:25 tak seedha dukaan ke table par raha.",
       "Ramesh ke jeb me nakli angoothi ke maap ka ek polish kiya hua pitaal ka chhalla aur ek dusre shehar ki karigar ki parchi mili."],
      0,
      "Sheetal (bill log) aur Hari (machine log) ka alibi pakka hai. Mr. Anand sirf customer the aur tray unke saamne hi table "
      "par dikhi — wo badal nahi sakte the. Ramesh ke jeb me nakli polish kiya hua chhalla aur parchi mili: adla-badli uske haath se hui."),

    C("Courier Ka Khula Parcel", "medium",
      "Ek costly watch ka courier parcel godown se nikla to uska seal khula hua aur watch gayab thi. Godown me parcel 2:00 baje sealed "
      "dekha gaya aur 3:00 baje delivery van me chadhne par khula mila.",
      [("Imran", "godown loader", "Main 2 se 3 baje trucks se maal utaar raha tha."),
       ("Sonia", "sorting incharge", "Main sorting table par thi."),
       ("Vijay", "van driver", "Main van lekar 2:45 par godown pahuncha."),
       ("Alka", "supervisor", "Main office me inventory file bhar rahi thi.")],
      ["Parcel ka seal blade se kata gaya, aur wapas sticker se chipka diya gaya — kaam shant jagah par kisi ne 5 minute me kiya.",
       "Truck-unloading ka camera: Imran 2:00 se 3:00 tak bina ruke bhaari cartons utaarta dikha.",
       "Sorting table ke weighing machine ka log: Sonia ne 2:00 se 3:00 ke beech 110 parcels weigh kiye — har 30 second me ek.",
       "Van ka GPS: van 2:45 se pehle godown ke gate ke bahar thi hi nahi — wo 2:50 par andar aayi.",
       "Alka ke office ki inventory file ka edit log 2:00 se 3:00 tak ek hi entry (2:05) dikhata hai, baaki waqt file band thi, aur uske laptop ke paas ek chhota blade-cutter mila."],
      3,
      "Imran (unloading camera), Sonia (weighing log) aur Vijay (GPS: van baad me aayi) ka alibi pakka hai. Alka ne 'file bhar "
      "rahi thi' kaha par file ka log sirf ek entry dikhata hai, aur uske paas blade-cutter mila."),

    C("Film Set Ka Gayab Costume", "medium",
      "Film set se hero ka lead-costume (sherwani) shoot ke pehle gayab hua. Costume van ka lock 6:00 se 6:30 ke beech khula tha.",
      [("Dolly", "costume designer", "Main 6 se 6:30 hero ko makeup van me style kar rahi thi."),
       ("Karan", "spot boy", "Main sets par lights check kar raha tha."),
       ("Rupa", "dresser", "Main costume van ke bahar charpai par thi, andar nahi gayi."),
       ("Mukesh", "production manager", "Main call sheet bana raha tha.")],
      ["Costume van ka lock 6:08 par khula, 6:20 par band — van ki chabi sirf dresser aur production ke paas hoti hai.",
       "Makeup van ke camera me Dolly aur hero 6:00 se 6:35 tak saath dikhe.",
       "Lights ke DMX log me Karan ke tablet par 6:00 se 6:30 tak har 2 minute me setting badli.",
       "Production office ke printer log: Mukesh ne 6:00 se 6:30 ke beech 8 call sheets nikaalin, har ek 3-4 minute ke gap par.",
       "Van ke paas lagi charpai ke neeche costume ke zari ke dhaage ke tukde mile, aur Rupa ki chappal par zari ka dhaga chipka tha."],
      2,
      "Chabi sirf dresser aur production ke paas thi. Mukesh ka printer-log, Dolly ka camera aur Karan ka DMX log pakke hain. "
      "Rupa ne 'andar nahi gayi' kaha, par uski chappal par zari ka dhaga aur charpai ke neeche zari ke tukde mile."),

    C("Exam Centre Ki Badli Hui Copy", "medium",
      "Board exam ke baad ek student Anjali ki answer-sheet kisi aur ki sheet se badal di gayi. Sheets 1:00 se 1:30 ke beech "
      "packing room me thin, jahan ek hi table par rakhi gayi thin.",
      [("Mr. Pawar", "invigilator", "Main 1 baje se hall ka attendance sheet mila raha tha."),
       ("Mrs. Iyer", "centre superintendent", "Main principal se call par thi."),
       ("Deepti", "clerk", "Main sheets gin kar packet me daal rahi thi."),
       ("Salim", "peon", "Main bahar ghanti bajane aur gate band karne me tha.")],
      ["Sheets 1:00 se 1:30 ke beech packing room me ek hi table par thin; badli sirf tabhi ho sakti thi jab koi andar tha.",
       "Mrs. Iyer ka call record: 1:00 se 1:32 tak ek hi lamba call, tower principal ke office ke paas.",
       "Salim ka ghanti-panel log: 1:10 aur 1:25 par ghanti, aur gate ka sensor 1:15 aur 1:28 par band hua.",
       "Hall ke attendance sheet par Mr. Pawar ke 4 alag hastakshar 1:05, 1:12, 1:20, 1:27 par hain, har ek hall ke teacher ke saamne.",
       "Packet-count ki parchi par Deepti ne 1:20 par likha '119', par asli packet me 120 sheets thin, aur Anjali ki sheet ke upar Deepti ke pen ki neeli syahi ka naya number likha tha."],
      2,
      "Mrs. Iyer (call), Salim (ghanti/gate log) aur Mr. Pawar (hastakshar) us dauran packing room me nahi ho sakte the. Sirf "
      "Deepti andar thi, aur Anjali ki sheet par uski neeli syahi ka naya number likha mila."),

    C("Cyber Cafe Ka Leak Hua Photo", "medium",
      "Cyber cafe ke ek computer par Meena ki private photo kisi ne khol kar print kar li, jo printer ke tray me mili. Print 5:40 pm par hua.",
      [("Owner Sanjay", "cafe malik", "Main counter par billing kar raha tha."),
       ("Pintu", "helper", "Main bahar chai lene gaya tha."),
       ("Rohit", "regular customer", "Main 5 baje se booth 3 me exam form bhar raha tha."),
       ("Farah", "customer", "Main printer ke paas hi baithi thi, par maine kuch print nahi kiya.")],
      ["Print Meena ke account ke 'shared' folder se 5:40 pm par booth 2 ke computer se hua.",
       "Booth 3 ke computer ka login log: Rohit 5:00 se 5:55 tak lagataar form bhar raha tha; keyboard idle time zero.",
       "Counter ke billing software ka log: Sanjay ne 5:35 se 5:45 ke beech 6 bill banaye.",
       "Chai ki dukaan ka UPI receipt: Pintu ne 5:30 par chai li aur 5:50 par laut aaya.",
       "Booth 2 ke computer par Farah ke Gmail ka login khula tha, aur uska mouse 5:38 par shared folder tak gaya."],
      3,
      "Print booth 2 se hua. Rohit booth 3 me tha, Sanjay billing me aur Pintu chai lene gaya tha. Booth 2 par Farah ka "
      "Gmail khula tha aur usne shared folder tak mouse chalaya — 'maine kuch print nahi kiya' galat nikla."),

    C("Cooperative Bank Ki Passbook Entry", "medium",
      "Cooperative bank ke ek khate me raat ke time kisi ne ₹50,000 ki galat entry kar di. Entry bank ke back-office terminal se "
      "5:40 pm par hui, jab counter band ho chuka tha.",
      [("Manager Verma", "branch manager", "Main 5:30 baje nikal gaya tha, mere ghar ka CCTV dekh lo."),
       ("Clerk Nisha", "clerk", "Main 5:45 tak cash gin rahi thi."),
       ("Guard Shankar", "guard", "Main gate par tha aur andar kisi ko nahi jaane diya."),
       ("Intern Kabir", "intern", "Mujhe terminal ka password hi nahi pata.")],
      ["Entry 5:40 pm ko manager ke login (verma) se hui; kaam terminal par hi hota hai, remote se nahi.",
       "Cash vault ka camera: Nisha 5:20 se 5:50 tak teen logon ke saath cash gin rahi thi — kisi ne use hilte nahi dekha.",
       "Gate ka register aur CCTV: Shankar poori shaam gate par; us time sirf teen staff andar the — Nisha, Kabir aur Verma.",
       "Verma ke ghar ke CCTV me wo 6:25 par pahunche; bank se ghar ka raasta 50 minute ka hai, aur toll ka receipt 5:35 par bank ke paas ka hai.",
       "Kabir ke phone me 5:41 par 'sorry sir, login galti se khul gaya' ka draft mila, jo usne Verma ko bheja nahi."],
      3,
      "Nisha vault camera me thi, aur Verma toll aur ghar ke CCTV se door the, guard andar kisi aur ko nahi jaane de raha tha. "
      "Bacha Kabir: Verma ke login ka password usne dekh liya tha, usi se entry ki, aur 'password nahi pata' jhoot nikla."),

    # ------------------------------------------------------------------ HARD (logic & deduction)
    C("Teen Jhooth, Ek Sach — Chai Ka Cup", "hard",
      "Office ka mehenga chinese cup toot gaya. Chaar colleagues me se ek ne toda. Un chaaron ne ek-ek bayan diya. Yaad rakho, "
      "poore group me sirf EK hi bayan sach hai.",
      [("Anita", "colleague 1", "Maine cup nahi toda."),
       ("Bharat", "colleague 2", "Cup Dinesh ne toda hai."),
       ("Chandra", "colleague 3", "Bharat sach bol raha hai."),
       ("Dinesh", "colleague 4", "Chandra jhooth bol raha hai.")],
      ["Niyam: chaaron bayano me se sirf ek hi sach hai.",
       "Cup in chaar me se hi kisi ne toda — baahar wale ne nahi.",
       "Agar Dinesh ne toda ho, to Bharat aur Chandra dono sach bolte — jo niyam ke khilaaf hai.",
       "Agar Anita ne toda ho, to uska bayan jhootha hoga aur baaki teen me se kitne sach nikalte hain, ginti karo.",
       "Har ek ko culprit maan kar sach bayanon ki ginti karo; jahan ginti 1 aaye wahi culprit hai."],
      0,
      "Anita culprit ho to: Anita jhoot, Bharat (Dinesh ne toda) jhoot, Chandra ('Bharat sach') jhoot, Dinesh ('Chandra jhoot') sach — "
      "bilkul ek sach. Dusre kisi ko culprit maanne par 0 ya 2+ sach aate hain. Culprit Anita."),

    C("Do Sach, Do Jhooth — Gayab Remote", "hard",
      "TV ka remote gayab hai. Chaar bhai-behenon ne bayan diye. Is baar poore group me theek DO bayan sach hain aur do jhooth.",
      [("Aarti", "badi behen", "Remote Bhavesh ne chhupaya hai."),
       ("Bhavesh", "bhai", "Chandni sach bol rahi hai."),
       ("Chandni", "behen", "Maine remote nahi chhupaya."),
       ("Deven", "chhota bhai", "Maine remote nahi chhupaya.")],
      ["Niyam: chaaron bayano me theek do sach hain.",
       "Remote in chaaron me se hi kisi ne chhupaya.",
       "Aarti sach ho to Bhavesh culprit hai; tab Bhavesh ka apna bayan kya hoga, dekho.",
       "Chandni aur Deven, dono ke bayan ek jaise hain (maine nahi chhupaya) — wo ya to dono sach honge ya dono jhooth me se ek.",
       "Har ek ko culprit maan kar sach ginti nikalo: jis case me ginti 2 aaye wahi sahi hai."],
      3,
      "Aarti culprit: Aarti ke 'Bhavesh ne' jhoot, Bhavesh ('Chandni sach') sach, Chandni sach, Deven sach — 3 sach, galat. "
      "Bhavesh culprit: Aarti sach, Bhavesh ('Chandni sach') sach, Chandni sach, Deven sach — 4 sach, galat. "
      "Chandni culprit: Aarti jhoot, Bhavesh ('Chandni sach') jhoot, Chandni jhoot, Deven sach — 1 sach. "
      "Deven culprit: Aarti jhoot, Bhavesh sach, Chandni sach, Deven jhoot — 2 sach. Yaani Deven culprit hai."),
]
