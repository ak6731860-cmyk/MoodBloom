"""Mystery Club — extra case files, batch B (12 cases)."""


def C(title, level, story, suspects, clues, culprit, solution):
    return {"title": title, "level": level, "story": story, "suspects": suspects, "clues": clues,
            "culprit": culprit, "solution": solution}


CASES_B = [
    C("Chhat Se Gayab Lehenga", "easy",
      "Society ki chhat par dopahar 2 se 3 baje ke beech sukhne daala hua shaadi ka lehenga gayab ho gaya. "
      "Chhat ka darwaza 2:20 par khula (sensor log).",
      [("Sunanda", "press-wali", "Main 2 se 3 apne thele par kapde press kar rahi thi."),
       ("Mr. Fernandes", "retired uncle", "Main apne flat me so raha tha."),
       ("Gudiya", "teen, 16 saal", "Main coaching class me thi."),
       ("Raman", "watchman", "Main gate par tha aur ek van ko bahar nikal raha tha.")],
      ["Chhat ke darwaze ka sensor: 2:20 par khula, 2:31 par band.",
       "Sunanda ke thele ki iron ka smart-meter: 2:00 se 3:00 lagataar bhaari load, saath hi 6 grahak ne paise diye.",
       "Gudiya ka coaching biometric: 2:00 se 3:30 tak andar.",
       "Gate ka camera: Raman 2:15 se 2:40 tak delivery van ke saath gate par dikha.",
       "Chhat ki taar par lehenge ke dupatte ka kinara Mr. Fernandes ki chhadi me atka mila, aur lift log me 2:18 par 4th floor se terrace ka button dabaya gaya, uske flat ki chabi se."],
      1,
      "Sunanda (meter), Gudiya (biometric) aur Raman (camera) ka alibi pakka hai. Mr. Fernandes ne 'so raha tha' kaha par lift "
      "log aur chhadi me atke dupatte ke kinare ne uski pol khol di."),

    C("Lab Ka Gayab Pen Drive", "easy",
      "College computer lab se ek project ka pen-drive 3:00 se 3:30 ke beech gayab hua. Lab ka darwaza khula rehta hai par entry register me naam likhna padta hai.",
      [("Meghna", "lab assistant", "Main store room me inventory kar rahi thi."),
       ("Prof. Arora", "guide", "Main faculty meeting me tha."),
       ("Tejas", "student", "Main canteen me dost ke saath tha."),
       ("Sana", "student", "Main aaj lab aayi hi nahi.")],
      ["Entry register me 3:00 se 3:30 ke beech koi naam nahi likha — kisi ne register bhara hi nahi.",
       "Meeting ke minutes par Prof. Arora ke signature 3:00 aur 3:45 par hain.",
       "Tejas ka UPI: canteen me 3:12 par chai; 3 dost ne use dekha.",
       "Store room ke inventory sheet par Meghna ke signature 3:10 aur 3:20 par hain.",
       "Lab ke printer ki queue me 3:14 par Sana ke roll number se ek print job mila."],
      3,
      "Prof. Arora (minutes), Tejas (UPI + dost) aur Meghna (signatures) lab me nahi the. Printer log me Sana ka roll number "
      "3:14 par mila — 'main lab aayi hi nahi' jhooth nikla."),

    C("Haldi Ka Daag", "easy",
      "Haldi se pehle dulhan ke safed dupatte par kisi ne haldi se haath ka chhapa laga diya. Chhapa LEFT haath ka hai, chhota hai aur "
      "ring-finger par ek gol khaali nishaan hai (anguthi jaisa).",
      [("Dadi", "dulhan ki dadi", "Main sofa par baithi bhajan sun rahi thi."),
       ("Pallavi", "bhabhi", "Main to photos kheench rahi thi, dupatte ko haath nahi lagaya."),
       ("Tanmay", "12 saal ka cousin", "Mujhe kuch nahi pata."),
       ("Chacha", "dulhan ke chacha", "Main mehmaano ko chai pila raha tha.")],
      ["Chhapa left haath ka hai, chhota aur ungliyan khuli hui.",
       "Chacha ke haath bade hain (large gloves wale) — chhapa ke naap se kaafi bada hota.",
       "Dadi ko arthritis hai, unki ungliyan mudi rehti hain; chhapa me ungliyan poori phaili hain.",
       "Chhapa me ring-finger par anguthi jaisa gol nishaan hai.",
       "Tanmay ka left haath plaster me hai, aur wo kabhi anguthi nahi pehenta. Pallavi ke left haath me shaadi ki anguthi hai."],
      1,
      "Chhapa chhota, left haath, khuli ungliyan aur anguthi wala. Chacha ke haath bade, Dadi ki ungliyan mudi, aur Tanmay ka "
      "left haath plaster me. Anguthi sirf Pallavi pehenti hai — 'dupatte ko haath nahi lagaya' jhooth tha."),

    C("School Bus Ka Gayab Tiffin", "easy",
      "School bus me ek bachche ka tiffin raaste me gayab ho gaya. Bus 7:30 se 8:15 tak chali; tiffin bag aagey wali seat par tha.",
      [("Driver Jagdish", "bus driver", "Main poore raaste gaadi chalata raha, peeche mudke nahi dekha."),
       ("Conductor Mahesh", "conductor", "Main peeche bachchon ko sambhal raha tha."),
       ("Teacher Kavya", "bus-teacher", "Main aagey wali seat par thi."),
       ("Aya Shobha", "bus aya", "Main darwaze ke paas khadi thi, har stop par bachchon ko utaar rahi thi.")],
      ["Tiffin ka bag aagey ki seat ke paas tha aur uska zip khula mila, andar ka paratha gayab tha.",
       "Bus ke dashcam (aage wale camera) ne dikhaya: Driver ke haath poore waqt steering par rahe.",
       "Peeche wale camera me Mahesh bachchon ke beech khada dikha, aage ki taraf ek baar bhi nahi aaya.",
       "Shobha ka stop-wise attendance: har stop par 3 minute tak bachchon ko utaarna — bag ko haath lagane ka time nahi.",
       "Teacher Kavya ke bag me paratha ka foil ka tukda mila aur uski ungliyon par aachar ka tel laga tha."],
      2,
      "Driver (dashcam), Mahesh (rear camera) aur Shobha (stop schedule) ka alibi pakka hai. Teacher Kavya aage ki seat par thi, "
      "tiffin ke paas — aur uske bag me paratha ka foil aur ungliyon par aachar ka tel mila."),

    C("Kirana Ki Gayab Dal", "easy",
      "Kirana store se 25 kg dal ki bori raat ko gayab ho gayi. Dukaan ka shutter bina todhe khula, chabi ki ek duplicate "
      "teen logon ke paas hai.",
      [("Seth Banwari", "malik", "Main raat 9 baje dukaan band karke ghar gaya tha."),
       ("Hariya", "naukar", "Main raat 10 baje tak dukaan ke bahar chabutre par baitha tha."),
       ("Mahipal", "supplier", "Main to us din shehar me tha hi nahi."),
       ("Laxmi", "safai-wali", "Main subah 6 baje aati hoon, raat ko kabhi nahi.")],
      ["Dukaan ka shutter chabi se khula; shutter ke paas bori ka dhaga aur dal ke daane mile.",
       "Seth Banwari raat 9:10 se ghar ke CCTV me dikhe, aur subah tak ghar se nahi nikle.",
       "Laxmi ke paas duplicate chabi nahi hai; chabi sirf Seth, Hariya aur Mahipal ke paas hai.",
       "Hariya ka phone raat 10 baje ke baad ghar ki tower par tha, 10:15 par UPI se dinner order kiya.",
       "Mahipal ka kehna ki wo shehar me nahi tha — par raat 11:30 par uske truck ka FASTag dukaan wali sadak ke toll par kata."],
      2,
      "Seth (ghar ka CCTV) aur Hariya (ghar par order) ka alibi pakka hai, Laxmi ke paas chabi hi nahi. Mahipal ne kaha shehar "
      "me nahi tha, par uske truck ka FASTag raat 11:30 par wahin kata."),

    # ---------------------------------------------------------------- MEDIUM
    C("Hospital Ki Gayab Report", "medium",
      "City hospital me ek patient ki blood-report kisi ne badal di, jisse galat dawa chal gayi (shukr hai, jaldi pakda gaya). "
      "Report 4:00 se 4:30 ke beech lab ke tray me thi.",
      [("Dr. Menon", "physician", "Main OPD me 4 se 5 patient dekh raha tha."),
       ("Nurse Linda", "ward nurse", "Main ward round par thi."),
       ("Technician Arvind", "lab technician", "Main sample machine par kaam kar raha tha."),
       ("Receptionist Seema", "reception", "Main reception par thi.")],
      ["Badli hui report par lab ke tray ka neeli ink ka stamp laga hai — stamp sirf lab ke andar rakha hota hai.",
       "OPD ki queue-system: Dr. Menon ne 4:00 se 5:00 tak har 5-6 minute me ek patient call kiya.",
       "Lab ke machine ka log: sample machine par kaam kar raha 'Arvind' ka login 4:00-4:30 lagataar active, har 2 minute me action.",
       "Reception ke desk ka camera: Seema poore ghante desk par thi aur lab ke taraf ek baar nahi gayi.",
       "Ward ke round-sheet me Linda ke signature 4:05, 4:12 aur 4:40 par hain — 4:12 aur 4:40 ke beech ka gap sheet me khaali hai, aur lab ke tray ke paas 4:20 par uske sneakers (squeaky) ki awaaz recorder me aayi."],
      1,
      "Dr. Menon (queue), Arvind (machine log) aur Seema (camera) lab ke paas nahi aa sakte the. Nurse Linda ki round-sheet "
      "me 4:12-4:40 ka gap tha aur usi dauran recorder me uske jooton ki awaaz lab ke paas aayi."),

    C("Ghat Par Doobti Cycle", "medium",
      "Subah ghat par ek bachche ki cycle Ganga kinare se paani me phek di gayi. 6:10 se 6:25 ke beech. Chaar log ghat par the.",
      [("Pandit Ji", "pujari", "Main 6 baje se aarti ki taiyari kar raha tha."),
       ("Naav wala Bhola", "naav chalane wala", "Main naav me sawari bithakar paar kar raha tha."),
       ("Ice-cream wala Pappu", "thele wala", "Main apna thela laga raha tha, 6:10 par pehla grahak mila."),
       ("Yoga-wali Mrs. Rao", "walker", "Main yoga kar rahi thi, kisi ki cycle nahi dekhi.")],
      ["Cycle paani me phenki gayi: uske paas ghat ki seedhi par geeli mitti ke bade chappal ke nishaan mile.",
       "Aarti ke camera (live stream): Pandit Ji 6:00 se 6:30 tak mandir ke andar dikhe.",
       "Bhola ki naav ka GPS tracker: 6:05 se 6:30 tak naav ghat se door, beech dhaara me.",
       "Pappu ke thele par pehla UPI 6:10 aur doosra 6:18 — dono grahak ne Pappu ko thele par dekha.",
       "Mrs. Rao ke jootes (yoga shoes) ke tale geeli mitti se bhare mile, aur chappal ke nishaan unke size ke hain."],
      3,
      "Pandit Ji (live stream), Bhola (GPS) aur Pappu (UPI + grahak) ghat ki seedhi par nahi the. Geeli mitti wale chappal ke nishaan "
      "Mrs. Rao ke jootes ke tale ke match karte hain — wo 'kuch nahi dekha' kehti thi."),

    C("Bakery Ki Chhoti Recipe Book", "medium",
      "Famous bakery ki handwritten secret recipe book dukaan band hone ke baad (9:00 pm) drawer se gayab mili. Drawer ki chabi malik aur head-baker ke paas hoti hai.",
      [("Owner Mrs. D'Souza", "malik", "Main 8:45 par ghar chali gayi thi."),
       ("Baker Anwar", "head baker", "Main 9:30 tak oven saaf kar raha tha."),
       ("Salesgirl Poorva", "counter girl", "Main 9 baje counter bandh karke nikal gayi."),
       ("Delivery boy Kallu", "delivery", "Main 9 baje ke baad dukaan aaya hi nahi.")],
      ["Drawer sahi chabi se khula; chabi sirf Mrs. D'Souza aur Anwar ke paas hoti hai.",
       "Dukaan ka alarm 9:05 par disarm hua aur 9:35 par arm hua — disarm code sirf malik aur head-baker ko pata hai.",
       "Mrs. D'Souza ka taxi receipt: 8:46 pm ko dukaan ke paas se ghar ke liye; ghar ka lift-camera 9:10 par ghar me.",
       "Poorva aur Kallu ke paas alarm ka code nahi hai aur chabi bhi nahi.",
       "Anwar ke oven-log (smart oven) ke hisaab se oven 9:00 par band tha aur 9:30 tak koi saaf-safai nahi hui; uske apron me ghee ke daag aur recipe-book ka kona mila."],
      1,
      "Chabi aur alarm code sirf malik aur head-baker ke paas the. Mrs. D'Souza 8:46 par nikal chuki thi (taxi + lift camera). "
      "Anwar ne '9:30 tak oven saaf' kaha, par smart oven ka log kuch aur kehta hai, aur uske apron me recipe-book ka kona mila."),

    C("Garage Ka Chhupa Hua Keyring", "medium",
      "Society me ek luxury car ka keyring gaadi ke maalik ke dopahar ke nap ke dauran (2 se 2:30) gayab hua. Keyring dining table ke paas hook par tha.",
      [("Vikrant", "maalik ka bhatija", "Main 2 se 3 apne kamre me exam ki padhai kar raha tha."),
       ("Mrs. Bose", "padosan", "Main 2:10 par sabzi dene aayi thi, 5 minute ruki."),
       ("Driver Pratap", "driver", "Main garage me gaadi saaf kar raha tha."),
       ("Maid Bina", "kaamwali", "Main rasoi me bartan dho rahi thi.")],
      ["Keyring ka hook dining table ke paas tha, aur dining table par ek seb ka chhilka mila.",
       "Mrs. Bose ka sabzi wala bill 2:10 ka hai, aur wo 2:15 par lift me ghar jaati camera me dikhi.",
       "Garage ke CCTV me Pratap 2:00 se 2:30 tak gaadi par kapda marta dikha, uska kapda garage ke bahar nahi gaya.",
       "Rasoi ka water-purifier log: 2:00 se 2:30 ke beech lagataar RO chalu (Bina ke bartan dhone ki awaaz bhi recorder me).",
       "Vikrant ke kamre ke study-table par seb ke chhilke ka dher aur uski ungliyon par seb ka juice laga mila; keyring uske bag ke andar ki jeb me mili."],
      0,
      "Dining table par seb ka chhilka tha — jisne seb khaya wahi wahan aaya. Mrs. Bose 2:15 par ja chuki thi, Pratap garage me "
      "tha, Bina rasoi me. Vikrant ne 'kamre me padh raha tha' kaha, par keyring uske bag me mili aur seb ke juice wali ungliyan."),

    C("Dandiya Night Ka Gayab Payal", "medium",
      "Dandiya night me ek khiladi ki chandi ki payal stage ke peeche se 9:30 se 9:50 ke beech gayab hui. Stage ke peeche entry sirf wristband walon ko hai.",
      [("Garba teacher Meera", "teacher", "Main 9:30 se 10 tak stage par steps sikha rahi thi."),
       ("DJ Rocky", "DJ", "Main DJ booth se gaana chala raha tha, 20 minute tak nikla nahi."),
       ("Volunteer Isha", "volunteer", "Main entrance par wristband laga rahi thi."),
       ("Photographer Ankit", "photographer", "Main stage ke saamne photos kheench raha tha.")],
      ["Payal peeche ke green room se gayi; wristband walon ko hi andar jaane diya jata hai.",
       "Stage ke live video me Meera 9:30 se 10:00 tak lagataar dikhi.",
       "DJ console ka log: Rocky ke tracks 9:30 se 9:55 tak manually change hue — har 3-4 minute me.",
       "Isha ke wristband-counter ka tally 9:30 se 9:50 ke beech 120 logon ka hai — har minute 5-6 band.",
       "Ankit ke camera ki shutter-count 9:30 par 14,200 aur 9:50 par 14,210 — sirf 10 photos 20 minute me, aur uske camera-roll me green room ke andar ki ek photo (9:41) mili."],
      3,
      "Meera (live video), Rocky (console log) aur Isha (wristband tally) us waqt apni jagah par the. Ankit ne 'stage ke saamne' "
      "kaha, par uske camera me sirf 10 photos hain aur ek photo green room ke andar ki — wo peeche gaya tha."),

    # ------------------------------------------------------------------ HARD
    C("Bijli Gayi, Cake Gaya", "hard",
      "Bijli 7:20 se 7:40 tak gayi. Is dauran dining area ke fridge se birthday cake gayab hua. Inverter sirf hall me chalta hai. "
      "Teen logon ke bayan sach hain, ek ka jhootha.",
      [("Aarav", "bhai", "Bijli jaate hi main hall me inverter ki light me mobile chalata raha, hall se hila nahi."),
       ("Bhavna", "behen", "Bijli jaane se pehle hi main chhat par chali gayi thi, neeche nahi aayi."),
       ("Charu", "mummy", "Main rasoi me phone par mausi se baat kar rahi thi, mombatti ke saath."),
       ("Dhruv", "papa", "Main office se laut raha tha, bijli aane ke baad ghar pahuncha.")],
      ["Bijli 7:20 par gayi aur 7:40 par aayi; fridge dining area me hai, hall se sirf ek darwaza door.",
       "Chhat ke darwaze ka sensor: Bhavna 7:05 par upar gayi, 7:50 tak darwaza dobara nahi khula.",
       "Dhruv ki cab trip 7:55 par ghar ke gate par khatam hui; gate ka camera usi time use andar aata dikhata hai.",
       "Rasoi ke landline ka call log: Charu ki mausi se baat 7:18 se 7:42 tak lagataar chali.",
       "Hall ki inverter-light ka motion sensor 7:24 se 7:36 tak 'koi nahi' dikha raha hai, aur Aarav ka mobile dining area ke wifi-router se 7:26 par connect hua."],
      0,
      "Bhavna chhat par thi (sensor), Dhruv 7:55 par aaya (cab + gate camera), Charu landline par thi (call log). Aarav ne kaha wo hall "
      "se hila nahi, par hall ka sensor 7:24-7:36 khaali tha aur uska mobile dining area ke router se connect hua — cake Aarav ne uthaya."),
]
