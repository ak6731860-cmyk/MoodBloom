"""MoodBloom Mystery Club — case files.

Every case is a small, fair detective puzzle:
  * `suspects`: (name, role, statement)  — exactly one statement is a lie / is contradicted by the evidence
  * `clues`   : revealed progressively (2 at the start, the rest on button press)
  * `culprit` : index into `suspects`
  * `solution`: the reasoning shown after the case ends

To add a case, copy one entry, keep 4 suspects and 5 clues, and make sure ONE suspect
fits every clue. `test_mystery_engine.py` checks the structure for you.
"""
from __future__ import annotations

CASES = [
    # ------------------------------------------------------------------ EASY
    {
        "title": "Dadaji Ki Pocket Watch",
        "level": "easy",
        "story": "Sunday dopahar, Sharma haveli. Lunch ke beech (1 se 2 baje) Dadaji ki 60 saal purani pocket watch "
                 "study room se gayab ho gayi. Study par taala laga tha, aur uski chabi puja-ghar ki thali me rehti hai.",
        "suspects": [
            ("Rohan", "pota, 14 saal", "Main poore time chhat par patang utha raha tha."),
            ("Meera Bua", "Dadaji ki beti", "Main poora waqt rasoi me poori tal rahi thi."),
            ("Karan", "driver", "Main gaadi dho raha tha."),
            ("Sunita", "kaamwali", "Main hall me jhaadu-pochha kar rahi thi."),
        ],
        "clues": [
            "Taala todha nahi gaya — chabi se hi khola gaya.",
            "Study ke darwaze ke handle par poori ke tel ke nishaan mile.",
            "1 se 2 ke beech gaadi gili aur chamakti hui mili, aur Karan ke kapde bhi geele the.",
            "Padosi ki photo me Rohan 1:30 baje chhat par patang ke saath dikh raha hai.",
            "Hall ke CCTV me Sunita poore ghante jhaadu-pochha karti dikhi; study wala corridor kabhi frame me nahi gaya.",
        ],
        "culprit": 1,
        "solution": "Taala chabi se khula, aur handle par poori ka tel mila. Karan (gaadi dhoti dikhi), Rohan (chhat par "
                    "photo) aur Sunita (CCTV) ka alibi pakka hai. Sirf Meera Bua kehti hain ki wo poori tal rahi thi — "
                    "tel unhi ke haath ka tha. Yaani wo rasoi se nikal kar puja-ghar se chabi lekar study gayi thi.",
    },
    {
        "title": "Hostel Ki Maggi Chori",
        "level": "easy",
        "story": "Boys hostel, teesri manzil. Raat ko pantry ka sara Maggi stock gayab mila. Pantry ka smart-lock "
                 "raat 2:30 baje khula tha, aur sab ko pata hai ki chori usi waqt hui.",
        "suspects": [
            ("Aman", "topper", "Raat bhar headphones laga ke padh raha tha, kamre se nahi nikla."),
            ("Bilal", "gamer", "3 baje tak gaming ki, phir so gaya. Kamre se nahi nikla."),
            ("Chetan", "gym freak", "Main 10 baje so gaya tha, subah 6 baje utha."),
            ("Dev", "chai-premi", "Main 1 baje chai peene bahar gaya tha, 15 minute me wapas aa gaya."),
        ],
        "clues": [
            "Pantry ka smart-lock log: 2:30 baje khula, 2:40 baje band.",
            "Dev ki chai wali dukaan ka UPI bill 1:05 baje ka hai, aur gate ke register me wo 1:20 par wapas aaya.",
            "Bilal ka online game history: 2:00 se 3:10 tak lagataar ek ranked match — beech me koi pause nahi.",
            "Aman ka YouTube 'study with me' live stream 2 se 3 baje chalu tha aur camera me wo desk par dikhta raha.",
            "Chetan ki smartwatch: 10 baje se 'sleep' mode, lekin 2:20 se 2:50 ke beech 1,200 kadam record hue.",
        ],
        "culprit": 2,
        "solution": "Chori 2:30 baje hui. Bilal poore waqt match me tha, Aman live stream par camera me tha, aur Dev 1:20 "
                    "tak wapas aa chuka tha. Chetan ne kaha wo 10 baje se so raha tha, par uski smartwatch ne 2:20-2:50 "
                    "ke beech 1,200 kadam ginay — wahi pantry gaya tha.",
    },
    {
        "title": "Birthday Cake Ka Gayab Tukda",
        "level": "easy",
        "story": "Zoya ke 16th birthday ki shaam. Party shuru hone se pehle chocolate cake ka bada tukda gayab ho gaya. "
                 "Cake fridge ke upar wali oonchi shelf par rakha tha.",
        "suspects": [
            ("Tara", "cousin, 5'8\"", "Main drawing room me gubbare laga rahi thi."),
            ("Uday", "bhai, 6'2\"", "Main dost ko lene station gaya tha, abhi wapas aaya."),
            ("Vimal", "chacha", "Main sofa par akhbaar padh raha tha."),
            ("Nisha", "padosan, 5'0\"", "Main abhi aayi hoon, rasoi me gayi bhi nahi."),
        ],
        "clues": [
            "Tukda left side se kata hai — kinare ka angle baayen haath se kaatne wale ka hai.",
            "Fridge ke paas ek stool khisaka hua mila.",
            "Uday ka cab receipt: station ki trip 6:45 se 7:40 tak — chori 7:00 se 7:20 ke beech hui.",
            "Tara aur Vimal, dono ki har photo me chamach/cup daayen haath me hai — dono right-handed hain.",
            "Nisha ke dupatte par chocolate cream ka daag hai, aur wo baayen haath se hi khati hai.",
        ],
        "culprit": 3,
        "solution": "Kaatne wala left-handed tha aur use stool chahiye tha, yaani chhote qad ka. Uday trip par tha, Tara aur "
                    "Vimal right-handed hain. Nisha left-handed hai, sirf 5 foot ki hai, aur dupatte par cream bhi mili.",
    },
    {
        "title": "Library Ki Aakhri Kitaab",
        "level": "easy",
        "story": "College library ke reference section se Premchand Rachnavali ka dusra volume gayab hai. Is section me "
                 "sirf PhD students, professors aur librarian ID card swipe karke ja sakte hain.",
        "suspects": [
            ("Prof. Kulkarni", "Hindi department", "Main dopahar ko gaya tha, shaam ko library me tha hi nahi."),
            ("Ishaan", "PhD student", "Main aaj library aaya hi nahi, ghar par thesis likh raha tha."),
            ("Reena", "librarian", "Main shaam 5:30 par closing ke time andar gayi thi bas."),
            ("Sameer", "BA student", "Mujhe to reference section me jaane ki ijazat hi nahi hai."),
        ],
        "clues": [
            "Kitaab ki issue-register me koi entry nahi hai — kitaab bina issue hue gayi.",
            "Reference section ke gate ka swipe log: Kulkarni 2:05, Ishaan 4:10, Reena 5:30.",
            "Reena ne 4:00 baje inventory me kitaab shelf par dekhi thi; 5:00 baje wo gayab thi.",
            "Sameer ke paas reference section ka access card hai hi nahi — gate uske liye khulta hi nahi.",
            "Ishaan ne 4:15 baje WhatsApp status par 'library vibes' ki photo lagayi aur baad me delete kar di.",
        ],
        "culprit": 1,
        "solution": "Kitaab 4:00 se 5:00 ke beech gayab hui. Us ghante me sirf Ishaan ne swipe kiya (4:10). Kulkarni pehle "
                    "aur Reena baad me gayi, Sameer andar ja hi nahi sakta. Ishaan ka 'main aaya hi nahi' bayan uske "
                    "swipe aur delete kiye status se jhootha nikla.",
    },
    {
        "title": "Toota Hua Gamla",
        "level": "easy",
        "story": "Dopahar 2 baje drawing room ki shelf se chini mitti ka mehenga gamla gir kar toot gaya. Shelf zameen "
                 "se saadhe paanch foot ooncha hai. Ghar me chaar log the.",
        "suspects": [
            ("Pinku", "7 saal, 4 foot", "Main bagal ke kamre me cartoon dekh raha tha."),
            ("Papa", "office wale", "Main to office me tha, shaam ko aaya."),
            ("Dadi", "75 saal", "Main so rahi thi, kuch nahi suna."),
            ("Bua", "mehmaan", "Mujhe to pata bhi nahi gamla toota, main baahar baagh me thi."),
        ],
        "clues": [
            "Gamle ke tukde shelf ke theek neeche mile — gamla seedha dhakka lagne se gira, kisi ne uthaya nahi.",
            "Peele rang ka ek dhaga toote hue tukdon ke beech phansa mila.",
            "Papa ka office swipe: 10:05 am se 6:10 pm, lunch ke liye bhi bahar nahi gaye.",
            "Pinku 4 foot ka hai aur koi stool/kursi khiski hui nahi mili — wo shelf tak pahunch hi nahi sakta tha.",
            "Dadi aur Pinku dono safed kapde me hain; baagh me Bua ka peela dupatta ek kone me atka mila.",
        ],
        "culprit": 3,
        "solution": "Gamla dhakke se gira; Pinku itna chhota hai ki shelf tak nahi pahunchta, Papa office me the. Dadi "
                    "safed kapde me thi. Peela dhaga Bua ke peele dupatte ka tha — wo gamle se takrayi aur ghabra kar "
                    "baagh me chali gayi.",
    },

    # ---------------------------------------------------------------- MEDIUM
    {
        "title": "Shaadi Ka Gayab Haar",
        "level": "medium",
        "story": "Jaipur ki ek shaadi. Sangeet aur phero ke beech dulhan ka bhaari polki necklace bridal-room ke "
                 "locker se gayab ho gaya. Locker sahi code se khula tha, tod-phod nahi hui.",
        "suspects": [
            ("Rhea", "makeup artist", "Main us waqt dulhan ki saheli ke mehendi touch-up me thi."),
            ("Danish", "photographer", "Main chhat se drone shoot kar raha tha."),
            ("Kavita Mausi", "dulhan ki mausi", "Main poore waqt dulhan ke saath mandap me baithi thi."),
            ("Prakash", "event manager", "Main caterers se phone par baat kar raha tha."),
        ],
        "clues": [
            "Chori raat 9:05 se 9:20 ke beech hui; locker ka code shaadi ki date tha, jo card par chhapi hui thi.",
            "Locker ke handle par gulab-itr ki tez khushboo aa rahi thi.",
            "Rhea ka mehendi touch-up ka video 9:00 se 9:30 tak chalta raha — wo kamre se bahar gayi hi nahi.",
            "Danish ka drone flight log: 9:00 se 9:25 tak chhat par; Prakash ka call log: 9:00 se 9:25 tak ek hi call, tower kitchen ke paas.",
            "Mandap ke CCTV me 9:05 par ek mahila uthkar andar ki taraf gayi aur 9:22 par laut aayi — gulabi saree wali Mausi ke bagal ki seat khaali thi.",
        ],
        "culprit": 2,
        "solution": "Code card par chhapa tha, to koi bhi use jaan sakta tha — isliye alibi dekhne padte hain. Rhea video me, "
                    "Danish drone log me aur Prakash call log me pakke hain. Mandap ke CCTV me sirf Kavita Mausi 9:05-9:22 "
                    "uthi, aur locker par unka gulab-itr tha — 'poore waqt mandap me thi' wala bayan jhootha hai.",
    },
    {
        "title": "Society Ki Tanki Ka Valve",
        "level": "medium",
        "story": "Subah 6 baje society me paani nahi aaya. Chhat ki tanki ka main valve raat me kisi ne poora band kar "
                 "diya tha. Valve itna jam hai ki bina wrench ke nahi ghoomta.",
        "suspects": [
            ("Bahadur", "watchman", "Main raat bhar gate par pehra de raha tha."),
            ("Mr. Mehta", "society secretary", "Main kal raat Surat me shaadi me tha."),
            ("Pappu", "plumber", "Mujhe raat ko society aane ka koi kaam nahi tha, mera off tha."),
            ("Neel", "17 saal ka ladka", "Main raat 11 baje so gaya tha."),
        ],
        "clues": [
            "Valve par ghisi hui, purani wrench ke nishaan hain — society ki apni naya wrench to tool room me band hai aur uske nishaan alag hote.",
            "Chhat ka darwaza raat ko andar se band hota hai; uski chabi Bahadur, Mehta aur plumber ke paas rehti hai.",
            "Gate ka CCTV: Bahadur poori raat gate par dikha. Mehta ka train ticket (PNR) Surat ka 'journey completed' dikha raha hai.",
            "Neel ke paas koi chabi nahi, aur uske ghar me koi wrench nahi. Pappu ke tool-bag me ek ghisi hui purani wrench mili.",
            "Pappu ka WhatsApp status: 'Teen mahine ka bill atka hai... ab paani bhi rukega'.",
        ],
        "culprit": 2,
        "solution": "Valve purani, ghisi wrench se band hua — plumber ke apne tool se. Bahadur gate par CCTV me, Mehta Surat "
                    "me, aur Neel ke paas na chabi na wrench. Chhat ki chabi aur purani wrench sirf Pappu ke paas thi, aur "
                    "uske status me bill ka gussa saaf dikhta hai. 'Mera off tha' bayan jhootha tha.",
    },
    {
        "title": "Salary Sheet Me Gadbad",
        "level": "medium",
        "story": "Month-end par pata chala ki salary Excel me ek employee (E-114, Simran) ki salary raat ko chupchaap badha "
                 "di gayi. File 'hr_shared' account se 11:42 pm par edit hui, office ke Floor-2 Wi-Fi se.",
        "suspects": [
            ("Pooja", "HR executive", "Main laptop lene 11:05 par aayi thi aur 11:15 tak nikal gayi."),
            ("Rakesh", "IT admin", "Main 9 baje ghar chala gaya tha, uske baad office nahi aaya."),
            ("Simran", "accounts, E-114", "Mujhe to pata bhi nahi tha ki meri salary badhi."),
            ("Yash", "intern", "Mere paas to file ka access hi nahi hai."),
        ],
        "clues": [
            "'hr_shared' ka password sirf HR aur accounts ko pata hai; intern Yash ke paas wo nahi hai.",
            "Floor-2 Wi-Fi se edit hua, yaani edit karne wala 11:42 par office me physically maujood tha.",
            "Card access log (9 pm ke baad): Rakesh out 9:10, Simran out 8:40, Pooja in 11:05. Pooja ka 'out' swipe nahi hai.",
            "Guard ke register me Pooja ka nikalne ka time 12:10 am likha hai (tailgating karke nikli).",
            "Rakesh ka VPN session 9:12 par band hua aur dobara nahi khula; Simran ka laptop raat bhar ghar ke Wi-Fi par tha.",
        ],
        "culprit": 0,
        "solution": "Edit 11:42 par office Wi-Fi se hui, yaani us waqt office me koi tha. Rakesh aur Simran 9 baje se pehle "
                    "nikal chuke the, Yash ke paas password nahi. Sirf Pooja 11:05 se 12:10 tak office me thi — 'main "
                    "11:15 tak nikal gayi' bayan guard ke register se jhootha nikla. Usne Simran ko fasane ke liye uski "
                    "salary badhayi.",
    },

    # ------------------------------------------------------------------ HARD
    {
        "title": "Paper Leak Ki Raat",
        "level": "hard",
        "story": "School ka Class-10 Math ka paper Thursday raat 9:40 par WhatsApp par leak ho gaya. Original file "
                 "password-protected hai. Password sirf HOD Sharma aur exam coordinator Kapoor ko pata hai. Leak hui "
                 "file ka metadata kehta hai: 'last opened: staffroom-pc3, 9:12 pm'.",
        "suspects": [
            ("Mr. Sharma", "HOD", "Main 8 baje tak school me tha, phir seedha ghar gaya."),
            ("Ms. Kapoor", "exam coordinator", "Main shaam 6 baje hi nikal gayi thi. Mujhe school ka PC chalana bhi theek se nahi aata."),
            ("Mr. Joshi", "Math teacher, paper setter", "Main teen din se Pune me shaadi me hoon."),
            ("Verma", "clerk", "Mujhe password nahi pata, meri duty sirf photocopy ki hai."),
        ],
        "clues": [
            "File bina password ke khuli nahi ho sakti — kholne wale ko password pata tha.",
            "School gate register: Sharma out 8:05 pm. Kapoor aur Joshi ki us din koi entry nahi hai.",
            "Staffroom-pc3 ka remote-access (AnyDesk) log: 9:12 par ek ghar ke internet se connection, jis IP ka broadband Ms. Kapoor ke naam registered hai.",
            "Sharma ka phone 9:00 se 10:00 tak ek doctor ke clinic ki Wi-Fi par tha (parchi bhi mili).",
            "Joshi ke paas file hai par password nahi; Verma ke paas na file thi na password.",
        ],
        "culprit": 1,
        "solution": "Password sirf Sharma aur Kapoor ko pata tha. Sharma 8:05 par nikla aur 9 baje clinic me tha. 9:12 par pc3 "
                    "ko remote se kholne wala Kapoor ke ghar ke broadband se juda tha — to school aane ki zaroorat hi nahi "
                    "padi. 'Mujhe PC chalana nahi aata' bayan jhootha tha.",
    },
    {
        "title": "Teen Ghadiyan, Ek Chori",
        "level": "hard",
        "story": "Friday shaam accounts office ki tijori se 2 lakh rupaye gayab. Tijori ke electronic lock ka log (server "
                 "time, bilkul sahi) kehta hai: khula 4:10 pm par, 4 minute ke liye. Office me teen ghadiyan hain: canteen "
                 "ki deewar-ghadi 20 minute AAGE chalti hai, meeting room ki 15 minute PEECHE, reception ki bilkul sahi.",
        "suspects": [
            ("Anil", "accountant", "Jab canteen ki ghadi me 4:10 baje the, tab maine chai li — main wahin tha."),
            ("Bhavna", "HR", "Meeting 4:10 (meeting room ki ghadi ke hisaab se) par shuru hui, main usme thi."),
            ("Chirag", "receptionist", "Main 4:00 se 4:30 tak reception par baitha tha."),
            ("Deepak", "peon", "Main 4:10 ke aaspaas lift me tha."),
        ],
        "clues": [
            "Tijori sahi (server) time par 4:10 se 4:14 tak khuli rahi.",
            "Canteen ki ghadi 20 minute aage, meeting room ki 15 minute peeche, reception ki sahi chalti hai.",
            "Reception ke visitor register me Chirag ke hastakshar 4:05, 4:10 aur 4:20 ke hain; lift ka card-log: Deepak 4:08 se 4:14 lift me.",
            "Meeting room ke projector ka log (server time): 4:05 par on, aur Bhavna ka laptop 4:06 se connected.",
            "Canteen CCTV (server time): Anil 3:45 par andar aaya aur 4:05 par bahar nikal gaya.",
        ],
        "culprit": 0,
        "solution": "Anil ne jab canteen ki ghadi me 4:10 dekha tha, tab asal time 3:50 tha — usne galat ghadi se alibi bana "
                    "liya. Server time par wo 4:05 par canteen se nikal chuka tha, yaani 4:10 par tijori ke paas pahunch "
                    "sakta tha. Chirag (register), Deepak (lift log) aur Bhavna (projector log) ka alibi sahi waqt par pakka hai.",
    },
    {
        "title": "Aakhri Gulab Jamun",
        "level": "hard",
        "story": "Diwali ki raat ek dabbe me aakhri gulab jamun tha. Subah wo gayab mila. Chaar dost ghar par the. "
                 "Sabne ek-ek bayan diya — par yaad rakho: poore group me sirf EK hi insaan sach bol raha hai, baaki teen jhooth.",
        "suspects": [
            ("Aarav", "dost 1", "Gulab jamun Bhavik ne khaya hai."),
            ("Bhavik", "dost 2", "Gulab jamun Dhruv ne khaya hai."),
            ("Chirag", "dost 3", "Maine gulab jamun nahi khaya."),
            ("Dhruv", "dost 4", "Bhavik jhooth bol raha hai."),
        ],
        "clues": [
            "Niyam: chaaron bayano me se sirf ek hi sach hai.",
            "Gulab jamun sirf in chaar me se kisi ek ne khaya — kisi bahar wale ne nahi.",
            "Agar Aarav culprit nahi hai to uska bayan jhootha hai, yaani Bhavik ne nahi khaya.",
            "Agar Chirag ne khaya, to uska bayan 'maine nahi khaya' jhootha hoga.",
            "Har ek ko culprit maan kar dekho aur ginti karo ki kitne bayan sach nikalte hain; jahan sach ki ginti ek aaye wahi asli culprit.",
        ],
        "culprit": 2,
        "solution": "Aarav culprit ho to Chirag aur Dhruv dono sach bolte (2 sach) — galat. Bhavik culprit ho to Aarav, "
                    "Chirag aur Dhruv teeno sach (3) — galat. Dhruv culprit ho to Bhavik aur Chirag sach (2) — galat. Chirag culprit ho to "
                    "Aarav, Bhavik, aur Chirag teeno jhoot, sirf Dhruv ('Bhavik jhooth bol raha hai') sach — bilkul ek sach. "
                    "Asli culprit Chirag.",
    },
]

LEVELS = {
    "easy": ("🟢", "Easy", 30),
    "medium": ("🟡", "Medium", 50),
    "hard": ("🔴", "Hard", 80),
}


# --- extra case files (originals stay FIRST so indexes remain stable) -------
from case_files_a import CASES_A  # noqa: E402
from case_files_b import CASES_B  # noqa: E402
from case_files_c import CASES_C  # noqa: E402
from case_files_logic import CASES_LOGIC  # noqa: E402

CASES = list(CASES) + CASES_A + CASES_B + CASES_C + CASES_LOGIC
