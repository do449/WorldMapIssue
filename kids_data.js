// ============================================================================
// 🛡️ WorldMapIssue 키즈 모드 전용 데이터 계층 (kids_data.js)
// - 성인 뉴스 파이프라인과 데이터 단계에서 완전 분리
// - 연령 단계(elem: 초등 / middle: 중등)별 독립 데이터셋 · 화이트리스트 · 용어집 · 퀴즈/미션
// - 최종 검수일: 2026-12-21
// ============================================================================
(function (global) {
    const KIDS_REVIEW_DATE = '2026-12-21';
    const KIDS_REPORTED_KEY = 'wmi_kids_reported_ids_v1';

    // 1. 주제 분류 단계 차단 정규식 (전쟁·범죄·정치 갈등·성인 이슈 원천 제외)
    const KIDS_BLOCK_REGEX = /(\bwar\b|missile|bomb|terror|murder|kill(ed|ing)?|shooting|rape|assault|crime|criminal|arrest(ed)?|prison|jail|drug|meth|cartel|scandal|protest|riot|strike|election|trump|macron|putin|parliament|senate|congress|impeach|veto|tariff|sanction|abuse|victim|death|dead|suicide|weapon|gun|penis|sex(ual)?|nude|alcohol|tobacco|gambling|corrupt|bribe|fraud|전쟁|미사일|폭탄|폭발|테러|살인|폭행|총격|범죄|구속|체포|교도소|마약|성폭행|성추행|사망|숨져|자살|탄핵|대선|총선|시위|파업|비리|뇌물|불법|사기|스캔들|관세|제재|정쟁|정당|국회|대통령|검찰|기소|압수수색|화염병|약탈|도주)/i;

    // 2. 연령별 허용 주제 화이트리스트 정규식 (스포츠·문화·과학·동물·환경·축제)
    const KIDS_ALLOW_TOPIC_REGEX = {
        elem: /(space|mars|rover|nasa|planet|star|rocket|robot|science|dinosaur|fossil|animal|wildlife|panda|penguin|whale|dolphin|turtle|otter|kangaroo|koala|tiger|lion|giraffe|bird|bee|coral|forest|ocean|recycle|nature|festival|museum|puppet|music|art|book|library|olympic|soccer|football|baseball|swimming|badminton|marathon|우주|화성|로켓|로봇|과학|공룡|화석|동물|판다|펭귄|고래|돌고래|거북|수달|캥거루|코알라|호랑이|사자|기린|숲|바다|재활용|자연|환경|축제|박물관|인형극|음악|미술|도서관|올림픽|축구|야구|수영|배드민턴|마라톤)/i,
        middle: /(space|mars|rover|nasa|planet|telescope|satellite|rocket|robot|science|ai\b|technology|climate|renewable|solar|energy|plastic\s*ban|ecosystem|conservation|wildlife|biodiversity|animal|ocean|forest|recycle|festival|museum|unesco|heritage|architecture|literature|orchestra|art|culture|music|olympic|championship|soccer|football|cricket|tennis|badminton|swimming|athletics|우주|화성|로켓|망원경|인공위성|로봇|과학|인공지능|기술|기후|재생에너지|태양광|친환경|생태계|생물다양성|동물|바다|숲|재활용|환경|축제|박물관|유네스코|문화유산|전통|음악|미술|문학|올림픽|선수권|축구|야구|배드민턴|수영|육상)/i
    };

    // 3. 검수된 키즈 화이트리스트 실시간 RSS (연령별 분리)
    const KIDS_WHITELIST_RSS = {
        elem: [
            { id: 'timeforkids', name: 'TIME for Kids', url: 'https://www.timeforkids.com/feed/', country: 'US', topic: 'culture' },
            { id: 'nasa', name: 'NASA Space News', url: 'https://www.nasa.gov/rss/dyn/breaking_news.rss', country: 'US', topic: 'science' }
        ],
        middle: [
            { id: 'timeforkids', name: 'TIME for Kids', url: 'https://www.timeforkids.com/feed/', country: 'US', topic: 'culture' },
            { id: 'nasa', name: 'NASA Science', url: 'https://www.nasa.gov/rss/dyn/breaking_news.rss', country: 'US', topic: 'science' },
            { id: 'bbc_sci', name: 'BBC Science & Environment', url: 'https://feeds.bbci.co.uk/news/science_and_environment/rss.xml', country: 'GB', topic: 'environment' }
        ]
    };

    // 4. 어려운 용어 사전 (연령 단계별 분리)
    const KIDS_GLOSSARY = {
        elem: {
            '생태계': '동물, 식물, 물, 흙이 서로 도우며 함께 살아가는 자연 공간이에요.',
            '탐사선': '사람 대신 우주나 행성에 날아가 사진과 자료를 보내는 로봇 우주선이에요.',
            '문화유산': '옛날부터 전해 내려와 모두가 소중히 지켜야 하는 보물과 전통이에요.',
            '재활용': '다 쓴 물건을 버리지 않고 깨끗이 손질해 새 물건으로 다시 쓰는 거예요.',
            '재생에너지': '햇빛이나 바람처럼 써도 사라지지 않고 환경을 지켜 주는 깨끗한 에너지예요.',
            '멸종위기': '동식물의 수가 아주 적어서 잘 보호하지 않으면 지구에서 사라질 수 있는 상태예요.',
            '서식지': '동물이나 식물이 먹이를 구하고 안전하게 살아가는 집 같은 자연 공간이에요.',
            '유네스코': '전 세계의 소중한 자연과 문화유산을 함께 지키는 국제 기구예요.',
            '인공지능': '컴퓨터가 사람처럼 스스로 배우고 생각하며 문제를 풀 수 있게 하는 기술이에요.',
            '올림픽': '전 세계 나라들의 운동선수들이 모여 우정을 나누며 실력을 겨루는 큰 대회예요.',
            'ecosystem': 'A natural community where animals, plants, water, and soil live together.',
            'rover': 'A robot vehicle that explores the surface of another planet like Mars.',
            'heritage': 'Special traditions, places, or treasures passed down from earlier generations.',
            'recycle': 'Turning used materials like paper or plastic into something new.',
            'endangered': 'Animals or plants with very few left that need protection.',
            'UNESCO': 'A global group that helps protect important nature and culture sites.'
        },
        middle: {
            '생물다양성': '지구에 다양한 종의 생물과 생태계가 조화롭게 공존하는 정도를 말해요.',
            '탄소중립': '배출한 온실가스만큼 숲 조성이나 친환경 기술로 흡수해 순배출을 0으로 만드는 목표예요.',
            '재생에너지': '태양광·풍력·수력 등 자연에서 지속적으로 얻을 수 있는 친환경 에너지원이에요.',
            '유네스코': '유엔 산하 교육·과학·문화 기구로, 인류가 공동 보존해야 할 세계유산을 지정해요.',
            '인공지능': '방대한 데이터를 학습해 패턴을 인식하고 예측·추론하는 컴퓨터 과학 기술이에요.',
            '탐사선': '행성·위성·소행성 등의 지질과 대기를 관측하기 위해 발사하는 무인 우주선이에요.',
            '생태계': '생물 군집과 빛·물·기후 같은 비생물 환경이 상호작용하는 순환 체계예요.',
            '지속가능': '현재 세대의 필요를 충족하면서도 미래 세대의 환경과 자원을 해치지 않는 방식이에요.',
            'biodiversity': 'The variety of living species and ecosystems that keep nature resilient.',
            'carbon-neutral': 'Balancing greenhouse gas emissions with equal carbon removal or clean energy.',
            'renewable': 'Energy from naturally replenished sources such as sunlight, wind, and water.',
            'ecosystem': 'An interconnected network of living organisms and their physical environment.',
            'UNESCO': 'The United Nations agency that designates and protects World Heritage Sites.',
            'rover': 'An automated scientific vehicle designed to study planetary geology and atmosphere.'
        }
    };

    // 5. 검수 완료된 키즈 전용 큐레이션 기사 (초등 elem / 중등 middle 데이터 단계 완전 분리!)
    const CURATED_KIDS_ARTICLES = {
        elem: {
            KR: [
                {
                    id: 'ke-kr-1', topic: 'culture', source: '키즈 세계탐험 편집부', date: '2026-12-18',
                    ko: { title: '서울 도심 공원에서 겨울 철새 관찰 교실이 열려요', summary: '겨울을 맞아 한강과 서울숲을 찾은 청둥오리와 기러기를 망원경으로 살펴보는 자연 교실이 열렸어요. 어린이들이 철새의 서식지와 생태계를 지키는 방법을 즐겁게 배웠어요.' },
                    en: { title: 'Winter Bird-Watching Class Opens in Seoul Parks', summary: 'Kids explored winter migratory birds along the Han River with binoculars and learned how to protect river ecosystems.' },
                    ja: { title: 'ソウルの公園で冬の渡り鳥観察教室が開催', summary: '漢江にやってきた冬の渡り鳥を双眼鏡で観察し、自然を守る方法を楽しく学びました。' }
                },
                {
                    id: 'ke-kr-2', topic: 'science', source: '키즈 과학탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '한국 로봇 연구팀, 바닷속 쓰레기를 줍는 물고기 로봇 공개', summary: '물고기처럼 부드럽게 헤엄치며 바다 생태계를 지키는 친환경 로봇이 개발됐어요. 플라스틱을 모아 재활용하는 데 도움을 줄 예정이에요.' },
                    en: { title: 'Korean Robotics Team Unveils Fish-Shaped Ocean Cleanup Robot', summary: 'A gentle swimming robot helps collect plastic from coastal waters so it can be recycled to protect marine wildlife.' },
                    ja: { title: '韓国の研究チーム、海のゴミを集める魚型ロボットを公開', summary: '魚のように泳ぎながら海のプラスチックを集め、リサイクルを助けるロボットが紹介されました。' }
                }
            ],
            JP: [
                {
                    id: 'ke-jp-1', topic: 'animals', source: '키즈 자연탐험 편집부', date: '2026-12-18',
                    ko: { title: '홋카이도 습지에 우아한 겨울 손님, 두루미 가족이 돌아왔어요', summary: '하얀 눈이 내리는 홋카이도의 멸종위기 두루미 서식지에 올해도 건강한 아기 두루미들이 찾아왔어요. 마을 사람들이 먹이를 챙기며 생태계를 지키고 있어요.' },
                    en: { title: 'Red-Crowned Cranes Return to Snowy Hokkaido Wetlands', summary: 'Endangered red-crowned cranes and their chicks arrived in Hokkaido wetlands, where local communities help care for their habitat.' },
                    ja: { title: '北海道の湿原にタンチョウの親子が飛来', summary: '雪化粧した北海道の湿原に今年もタンチョウがやってきました。地域の人々が自然環境を守っています。' }
                },
                {
                    id: 'ke-jp-2', topic: 'science', source: '키즈 과학탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '도쿄 어린이 과학관, 종이접기 원리로 접히는 우주 태양광 판 전시', summary: '일본의 전통 종이접기 기술이 우주 탐사선의 태양광 날개를 작게 접는 데 쓰인다는 재미있는 전시가 인기를 끌고 있어요.' },
                    en: { title: 'Tokyo Science Museum Shows Origami-Inspired Space Solar Panels', summary: 'A hands-on exhibit demonstrates how traditional paper folding helps spacecraft fold large solar wings tightly for launch.' },
                    ja: { title: '東京の科学館で折り紙の仕組みを使った宇宙太陽光パネルを展示', summary: '日本の伝統的な折り紙の技術が宇宙探査機のパネル収納に活かされていることを楽しく学べます。' }
                }
            ],
            US: [
                {
                    id: 'ke-us-1', topic: 'science', source: 'NASA Space News (키즈 요약)', date: '2026-12-18',
                    ko: { title: '화성 탐사선 퍼서비어런스, 신기한 줄무늬 바위를 발견했어요', summary: '미국 항공우주국(NASA)의 탐사선이 화성에서 옛날 물이 흘렀던 흔적이 담긴 멋진 줄무늬 바위를 사진으로 찍어 지구로 보내왔어요.' },
                    en: { title: 'Mars Rover Perseverance Spots Unusual Striped Rock', summary: 'NASA’s Mars rover photographed a colorful striped rock that gives scientists clues about ancient water on Mars.' },
                    ja: { title: '火星探査車パーサヴィアランス、珍しいしま模様の岩を発見', summary: 'NASAの探査車が火星で太古の水の痕跡を探る手がかりとなる岩を撮影しました。' }
                },
                {
                    id: 'ke-us-2', topic: 'culture', source: 'TIME for Kids (키즈 요약)', date: KIDS_REVIEW_DATE,
                    ko: { title: '세계 여러 나라 인형극이 한자리에 모이는 어린이 인형 박물관', summary: '손인형과 줄인형을 직접 만들어 보고 세계 각국의 옛이야기를 무대로 꾸며 볼 수 있는 즐거운 어린이 박물관이 소개되었어요.' },
                    en: { title: 'A Place for Puppets: Children’s Museum Celebrates World Storytelling', summary: 'Young visitors craft puppets and explore classic folktales from around the world in interactive workshops.' },
                    ja: { title: '世界の人形劇が集まる子ども向け人形博物館', summary: '手づくり人形で世界中の昔話を表現できる楽しい体験型博物館が紹介されました。' }
                }
            ],
            AU: [
                {
                    id: 'ke-au-1', topic: 'animals', source: '키즈 자연탐험 편집부', date: '2026-12-18',
                    ko: { title: '호주 야생동물 보호소, 유칼립투스 나무 1만 그루 심기 완료', summary: '귀여운 코알라와 캥거루가 편안하게 지낼 수 있도록 어린이 봉사단과 주민들이 함께 유칼립투스 서식지 숲을 넓혔어요.' },
                    en: { title: 'Australian Wildlife Volunteers Plant 10,000 Eucalyptus Trees for Koalas', summary: 'Families and school volunteers helped restore safe forest habitats for koalas and kangaroos.' },
                    ja: { title: 'オーストラリアでコアラのためのユーカリ1万本を植樹', summary: 'コアラやカンガルーが安心して暮らせる森を守るため、地元の子どもたちが植樹に参加しました。' }
                },
                {
                    id: 'ke-au-2', topic: 'science', source: '키즈 해양탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '호주 시드니 수족관, 아기 바다거북 바다로 돌려보내기 교실', summary: '다친 바다거북을 건강하게 돌본 뒤 맑은 바다로 안전하게 돌려보내며 해양 생태계 보호와 재활용의 중요성을 배웠어요.' },
                    en: { title: 'Sydney Aquarium Helps Rescued Baby Sea Turtles Return to the Ocean', summary: 'Kids learned how keeping beaches free of plastic helps sea turtles thrive in healthy ocean ecosystems.' },
                    ja: { title: 'シドニー水族館、保護した子ウミガメを海へ帰す体験教室', summary: '元気になったウミガメを海へ送り出し、海の自然を守る大切さを学びました。' }
                }
            ],
            BR: [
                {
                    id: 'ke-br-1', topic: 'environment', source: '키즈 자연탐험 편집부', date: '2026-12-18',
                    ko: { title: '아마존 숲에서 알록달록 새로운 나비와 개구리가 발견됐어요', summary: '지구의 허파라고 불리는 브라질 아마존 생태계에서 과학자들이 예쁜 무늬를 가진 새 곤충과 개구리를 찾아내 보호 연구를 시작했어요.' },
                    en: { title: 'Scientists Discover Colorful New Butterfly Species in Brazil’s Amazon', summary: 'Researchers exploring the Amazon rainforest recorded vibrant new butterflies and frogs in protected forest zones.' },
                    ja: { title: 'ブラジル・アマゾンの森で色鮮やかな新種のチョウを発見', summary: '地球の豊かな自然が残るアマゾンで、科学者たちが新しい生き物の観察を続けています。' }
                },
                {
                    id: 'ke-br-2', topic: 'sports', source: '키즈 스포츠탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '브라질 리우 해변, 어린이 축구·배구 우정 축제 열려', summary: '따뜻한 여름을 맞은 브라질 해변에서 동네 어린이들이 모여 함께 축구와 배구를 즐기며 협동심과 스포츠 정신을 키웠어요.' },
                    en: { title: 'Kids Soccer and Beach Sports Friendship Festival Opens in Rio', summary: 'Young players gathered on Rio beaches for friendly soccer games celebrating teamwork and fair play.' },
                    ja: { title: 'ブラジル・リオの海岸で子どもサッカー交流フェスティバル', summary: '地域の子どもたちが集まり、楽しく体を動かしながらチームワークを学びました。' }
                }
            ],
            DE: [
                {
                    id: 'ke-de-1', topic: 'environment', source: '키즈 과학탐험 편집부', date: '2026-12-18',
                    ko: { title: '독일 초등학교 지붕에 햇빛 발전기, 학교 전기를 스스로 만들어요', summary: '독일의 많은 학교들이 지붕에 태양광 판을 달아 깨끗한 재생에너지로 교실 불을 밝히고, 어린이들이 에너지 절약 실험을 하고 있어요.' },
                    en: { title: 'German Schools Generate Clean Solar Power on Classroom Roofs', summary: 'Students track how rooftop solar panels power their classrooms using clean renewable energy.' },
                    ja: { title: 'ドイツの小学校、屋根の太陽光発電で教室の電気を自給', summary: '再生可能エネルギーを使って教室の電気をつくり、子どもたちが環境学習を行っています。' }
                },
                {
                    id: 'ke-de-2', topic: 'culture', source: '키즈 문화탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '독일 베를린 자연사 박물관, 거대한 브라키오사우루스 공룡 탐험 교실', summary: '세계에서 가장 큰 공룡 화석이 전시된 박물관에서 어린이들이 공룡의 먹이와 발자국을 관찰하며 옛날 지구를 탐험했어요.' },
                    en: { title: 'Berlin Natural History Museum Hosts Giant Dinosaur Discovery Tour', summary: 'Young explorers studied giant dinosaur fossils and learned how paleontologists uncover ancient clues.' },
                    ja: { title: 'ドイツ・ベルリン自然史博物館で恐竜化石の子ども探検ツアー', summary: '巨大な恐竜骨格を間近で観察し、太古の生き物について楽しく学びました。' }
                }
            ],
            EG: [
                {
                    id: 'ke-eg-1', topic: 'culture', source: '키즈 역사탐험 편집부', date: '2026-12-18',
                    ko: { title: '이집트 카이로 박물관, 어린이를 위한 상형문자 그림 체험관 인기', summary: '고대 이집트 사람들이 쓰던 신기한 상형문자로 자기 이름을 직접 써 보고 피라미드 문화유산을 배우는 체험 프로그램이 열렸어요.' },
                    en: { title: 'Cairo Museum Opens Kids Hieroglyphics Drawing Workshop', summary: 'Young visitors learn how ancient Egyptian picture writing worked and write their own names in hieroglyphs.' },
                    ja: { title: 'エジプト・カイロの博物館で子ども向けヒエログリフ体験が人気', summary: '古代エジプトの象形文字で自分の名前を書く楽しい文化体験が開かれています。' }
                },
                {
                    id: 'ke-eg-2', topic: 'animals', source: '키즈 자연탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '이집트 홍해 바닷속 산호초 정원, 알록달록 열대어 관찰 교실', summary: '투명한 홍해 바다에 사는 산호초와 물고기 친구들을 지키기 위해 어린이들이 해양 생태계 보호 그림책을 함께 만들었어요.' },
                    en: { title: 'Red Sea Coral Reef Classroom Teaches Kids About Ocean Wildlife', summary: 'Students explored colorful coral reef fish and learned how clean oceans protect marine habitats.' },
                    ja: { title: 'エジプト紅海のサンゴ礁を守る子ども海洋自然教室', summary: '色とりどりの魚が暮らすサンゴ礁の生態系を守る方法を図鑑づくりで学びました。' }
                }
            ],
            SG: [
                {
                    id: 'ke-sg-1', topic: 'animals', source: '키즈 자연탐험 편집부', date: '2026-12-18',
                    ko: { title: '싱가포르 강변 공원, 도시 속 수달 가족을 지키는 안전 표지판 설치', summary: '깨끗한 강물 덕분에 싱가포르 도심에 살아가는 수달 가족을 보호하려고 공원 곳곳에 친절한 관찰 수칙 안내판이 세워졌어요.' },
                    en: { title: 'Singapore Parks Add Friendly Signs to Protect Urban Otter Families', summary: 'Clean waterways allow otter families to thrive in Singapore, and new park signs teach families how to observe them safely.' },
                    ja: { title: 'シンガポールの川沿い公園、カワウソ家族を守る案内板を設置', summary: 'きれいな川辺で暮らすカワウソを優しく見守るためのルールが公園に設置されました。' }
                },
                {
                    id: 'ke-sg-2', topic: 'environment', source: '키즈 과학탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '싱가포르 정원 도시, 옥상 텃밭에서 어린이들이 채소를 직접 길러요', summary: '높은 건물 옥상과 학교 마당에 친환경 텃밭을 만들어 빗물을 모으고 싱싱한 채소를 키우는 도시 농부 체험이 인기를 끌고 있어요.' },
                    en: { title: 'Singapore Kids Grow Fresh Vegetables in Rooftop School Gardens', summary: 'Students collect rainwater and grow herbs and greens in rooftop gardens to learn about sustainable cities.' },
                    ja: { title: 'シンガポールの小学校、屋上菜園で野菜づくりと環境学習', summary: '雨水を活用して屋上で野菜を育てるエコ体験が人気を集めています。' }
                }
            ],
            IN: [
                {
                    id: 'ke-in-1', topic: 'science', source: '키즈 과학탐험 편집부', date: '2026-12-18',
                    ko: { title: '인도 어린이 천문 캠프, 달 탐사선 모형 만들기 대회 개최', summary: '우주 과학에 관심이 큰 인도 어린이들이 모여 달 탐사선 모형을 만들고 밤하늘의 달 분화구를 망원경으로 관찰했어요.' },
                    en: { title: 'Young Astronomers in India Build Model Moon Rovers at Space Camp', summary: 'Students across India teamed up to design mini lunar rovers and observe Moon craters through telescopes.' },
                    ja: { title: 'インドの子ども天文キャンプで月面探査車モデル作り大会', summary: '宇宙が大好きな子どもたちが月面探査車の模型を作り、望遠鏡で月を観察しました。' }
                },
                {
                    id: 'ke-in-2', topic: 'animals', source: '키즈 자연탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '인도 숲속 보호구역, 멸종위기 벵골호랑이 서식지 지킴이 활동', summary: '인도의 국립공원에서 숲과 강을 깨끗이 가꾸어 호랑이와 공작새가 안전하게 살아가는 자연 생태계를 지키는 소식이 전해졌어요.' },
                    en: { title: 'India’s Wildlife Parks Celebrate Healthy Bengal Tiger Habitats', summary: 'Forest rangers and students work together to protect clean rivers and forests for tigers and peacocks.' },
                    ja: { title: 'インドの自然保護区でベンガルトラの森を守る環境活動', summary: 'トラやクジャクが安心して暮らせる森を守るため、地域全体で自然保護を進めています。' }
                }
            ],
            FR: [
                {
                    id: 'ke-fr-1', topic: 'culture', source: '키즈 문화탐험 편집부', date: '2026-12-18',
                    ko: { title: '프랑스 파리 도서관, 겨울방학 세계 동화책 축제 개막', summary: '파리의 아름다운 어린이 도서관에서 전 세계 그림책을 함께 읽고 삽화를 그려 보는 겨울 책 축제가 열렸어요.' },
                    en: { title: 'Paris Children’s Libraries Kick Off Winter Picture Book Festival', summary: 'Kids gather at Paris libraries to read illustrated stories from around the globe and draw their own characters.' },
                    ja: { title: 'フランス・パリの図書館で冬休みの世界絵本フェスティバル開幕', summary: '世界中の絵本を読み合い、イラストを描く子ども向けフェスティバルが開かれました。' }
                },
                {
                    id: 'ke-fr-2', topic: 'science', source: '키즈 과학탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '프랑스 툴루즈 우주 공원, 어린이 로켓 발사 원리 체험관 인기', summary: '실제 크기의 우주 로켓 모형 옆에서 별자리와 우주 탐사선의 작동 원리를 직접 실험해 보는 과학 체험이 열렸어요.' },
                    en: { title: 'Toulouse Space Park Invites Kids to Explore Rocket Science', summary: 'Hands-on exhibits let young visitors test how rockets launch and how satellites orbit Earth.' },
                    ja: { title: 'フランス・トゥールーズ宇宙テーマパークでロケット科学体験', summary: '実物大ロケット模型のそばで宇宙探査の仕組みを楽しく学べる体験が人気です。' }
                }
            ],
            KE: [
                {
                    id: 'ke-ke-1', topic: 'animals', source: '키즈 자연탐험 편집부', date: '2026-12-18',
                    ko: { title: '케냐 나이로비 국립공원, 어린이 야생동물 지킴이 탐험대 활동', summary: '기린과 얼룩말이 자유롭게 뛰노는 나이로비 국립공원에서 어린이들이 야생동물 서식지를 깨끗하게 가꾸는 활동에 참여했어요.' },
                    en: { title: 'Nairobi National Park Welcomes Junior Wildlife Rangers', summary: 'Young students learned how giraffes, zebras, and lions share Kenya’s protected savanna ecosystems.' },
                    ja: { title: 'ケニア・ナイロビ国立公園で子ども野生動物レンジャーが活動', summary: 'キリンやシマウマが暮らす国立公園で、子どもたちが自然保護について学びました。' }
                },
                {
                    id: 'ke-ke-2', topic: 'sports', source: '키즈 스포츠탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '케냐 고원 마을, 어린이 달리기·마라톤 꿈나무 교실 열려', summary: '세계적인 마라톤 선수들을 배출한 케냐의 고원 지역에서 어린이들이 바르게 달리는 자세와 건강한 생활 습관을 배웠어요.' },
                    en: { title: 'Kenyan Highland Towns Host Youth Running & Fitness Day', summary: 'Young runners practiced warm-ups and teamwork with local athletics coaches in Kenya’s famous Rift Valley.' },
                    ja: { title: 'ケニア高原の町で子どもランニング教室を開催', summary: '世界的なランナーを輩出するケニアで、子どもたちが走る楽しさと健康づくりを学びました。' }
                }
            ],
            GB: [
                {
                    id: 'ke-gb-1', topic: 'environment', source: 'BBC Science (키즈 요약)', date: '2026-12-18',
                    ko: { title: '영국 웨일스, 바다를 지키기 위해 플라스틱 물티슈 사용 금지 시작', summary: '바다와 강 생태계를 깨끗하게 지키려고 영국 웨일스에서 플라스틱이 들어간 물티슈 대신 친환경 종이 제품을 쓰기 시작했어요.' },
                    en: { title: 'Wales Begins Ban on Plastic Wet Wipes to Keep Rivers Clean', summary: 'Switching to plastic-free alternatives helps protect fish, seabirds, and coastal ecosystems.' },
                    ja: { title: '英国ウェールズ、川と海を守るプラスチック入りウェットティッシュ禁止を開始', summary: '海や川の生き物を守るため、環境にやさしい素材への切り替えが始まりました。' }
                },
                {
                    id: 'ke-gb-2', topic: 'culture', source: '키즈 문화탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '영국 런던 과학박물관, 어린이 발명가 상자 만들기 워크숍', summary: '종이와 재활용 재료로 움직이는 풍차와 작은 로봇 팔을 직접 만들어 보는 주말 발명 교실에 많은 가족이 참여했어요.' },
                    en: { title: 'London Science Museum Opens Weekend Young Inventors Workshop', summary: 'Kids used recycled craft supplies to build working windmills and simple mechanical grabbers.' },
                    ja: { title: 'ロンドン科学博物館で子ども発明家ワークショップ開催', summary: 'リサイクル素材で風車やロボットハンドを作る楽しい科学工作が行われました。' }
                }
            ],
            CN: [
                {
                    id: 'ke-cn-1', topic: 'animals', source: '키즈 자연탐험 편집부', date: '2026-12-18',
                    ko: { title: '중국 쓰촨 대나무 숲 보호구역, 아기 판다 쌍둥이 건강하게 자라요', summary: '촉촉한 대나무가 가득한 쓰촨성 판다 서식지에서 멸종위기 자이언트판다들이 안전하게 지낼 수 있도록 숲 생태계를 넓히고 있어요.' },
                    en: { title: 'Giant Panda Cubs Thrive in Sichuan’s Protected Bamboo Forests', summary: 'Wildlife keepers expanded quiet bamboo habitats so giant pandas can grow up safely in the wild.' },
                    ja: { title: '中国・四川省の竹林保護区で赤ちゃんパンダがすくすく成長', summary: '豊かな竹林を守りながら、ジャイアントパンダの生態系保全が進められています。' }
                },
                {
                    id: 'ke-cn-2', topic: 'science', source: '키즈 과학탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '중국 어린이 천문 과학관, 달과 별자리 모형 만들기 체험', summary: '천체 망원경으로 밤하늘을 관측하고 행성이 태양 주위를 도는 원리를 모형으로 배우는 어린이 우주 교실이 열렸어요.' },
                    en: { title: 'Young Stargazers Explore Planets and Constellations at Space Museum', summary: 'Children built solar system models and learned how planets orbit the Sun in interactive planetarium classes.' },
                    ja: { title: '中国の子ども天文科学館で惑星モデルづくりと星空観察会', summary: '望遠鏡で夜空を観察し、太陽系のしくみを楽しく学ぶ教室が開かれました。' }
                }
            ],
            CA: [
                {
                    id: 'ke-ca-1', topic: 'animals', source: '키즈 자연탐험 편집부', date: '2026-12-18',
                    ko: { title: '캐나다 호수 숲속, 나무로 댐을 짓는 부지런한 비버 관찰 이야기', summary: '맑은 호수가 많은 캐나다 숲에서 비버가 나뭇가지로 집을 지어 습지 생태계를 건강하게 만드는 신기한 자연의 지혜를 배워요.' },
                    en: { title: 'Busy Beavers Help Keep Canada’s Forest Wetlands Healthy', summary: 'Nature guides showed students how beaver dams create calm ponds that shelter fish, frogs, and waterbirds.' },
                    ja: { title: 'カナダの森で湿地を守るビーバーの巣づくり観察教室', summary: 'ビーバーがつくる池が魚や鳥の大切なすみかになる自然のしくみを学びました。' }
                },
                {
                    id: 'ke-ca-2', topic: 'science', source: '키즈 과학탐험 편집부', date: KIDS_REVIEW_DATE,
                    ko: { title: '캐나다 북부 밤하늘에 펼쳐진 초록빛 오로라, 어떻게 생길까요?', summary: '태양에서 날아온 작은 입자들이 지구 대기와 만나 아름다운 초록빛 커튼을 만드는 오로라의 과학 원리를 쉽게 알아봐요.' },
                    en: { title: 'How Northern Lights Paint Green Ribbons Across Canada’s Night Sky', summary: 'Kids discovered how tiny solar particles meet Earth’s atmosphere to create glowing aurora colors.' },
                    ja: { title: 'カナダ北部の夜空に輝く緑のオーロラ、そのふしぎな仕組み', summary: '太陽からの粒子が地球の大気と出会って光るオーロラの科学をやさしく紹介します。' }
                }
            ]
        },
        middle: {
            KR: [
                {
                    id: 'km-kr-1', topic: 'science', source: '청소년 과학·환경 리포트', date: '2026-12-18',
                    ko: { title: '한국 해양 로봇 연구진, 인공지능 기반 해양 미세 플라스틱 모니터링 기술 개발', summary: '자율주행 수중 로봇에 인공지능 영상 센서를 탑재해 연안 생태계의 플라스틱 분포를 정밀 분석하고 탄소중립 해양 보전에 활용하는 연구가 주목받고 있습니다.' },
                    en: { title: 'Korean Marine Engineers Develop AI Underwater Monitoring Robots', summary: 'Autonomous underwater sensors map coastal plastics to guide ecosystem restoration and sustainable ocean management.' },
                    ja: { title: '韓国の海洋研究チーム、AI搭載の水中環境モニタリングロボットを開発', summary: '自律型ロボットとAI解析で沿岸生態系のプラスチック分布を調査する研究が進んでいます。' }
                },
                {
                    id: 'km-kr-2', topic: 'culture', source: '청소년 문화탐구 리포트', date: '2026-12-18',
                    ko: { title: '한국 전통 공연 작품들, 내년 프랑스 아비뇽 연극제 공식 무대 진출', summary: '부산 지역 예술단이 제작한 창작 무대 작품들이 세계적 공연 예술 축제인 아비뇽 페스티벌에 초청되어 국제 문화 교류를 넓히고 있습니다.' },
                    en: { title: 'Korean Stage Productions Invited to France’s Avignon Festival', summary: 'Creative theatre works from Busan will represent Korean performing arts at one of Europe’s premier cultural festivals.' },
                    ja: { title: '韓国の舞台作品、来年のフランス・アヴィニョン演劇祭へ参加決定', summary: '釜山発の創作舞台が国際的な芸術祭に招かれ、文化交流の輪を広げています。' }
                }
            ],
            JP: [
                {
                    id: 'km-jp-1', topic: 'science', source: '청소년 과학탐구 리포트', date: '2026-12-18',
                    ko: { title: '일본 식물학계, 120년 만에 전국 각지에서 동시 개화하는 대나무 생태 연구', summary: '한 세기에 한 번 꽃을 피우는 대나무의 생물다양성과 토양 생태계 변화를 추적하는 공동 연구가 전국 학생 과학 동아리와 함께 진행되고 있습니다.' },
                    en: { title: 'Japanese Botanists Study Once-in-120-Years Bamboo Flowering Cycle', summary: 'Scientists and student clubs are tracking rare century-scale bamboo blooming and its effect on local forest biodiversity.' },
                    ja: { title: '日本各地で120年に一度の竹の開花、生態系への影響を科学調査', summary: '珍しい竹の一斉開花が森林の生物多様性に与える影響を研究者と学生が調査しています。' }
                },
                {
                    id: 'km-jp-2', topic: 'sports', source: '청소년 스포츠 리포트', date: '2026-12-18',
                    ko: { title: '일본 오키나와, 스포츠 발전 공로로 전설적 복싱 영웅에게 현민영예상 수여', summary: '꾸준한 훈련과 지역 청소년 체육 지원으로 귀감이 된 스포츠인이 오키나와현의 최고 영예상을 받으며 지역 스포츠 문화의 가치를 알렸습니다.' },
                    en: { title: 'Okinawa Honors Legendary Athlete for Youth Sports Mentorship', summary: 'Regional officials recognized decades of athletic excellence and community youth sports programs.' },
                    ja: { title: '沖縄県、青少年スポーツ振興の功績をたたえ県民栄誉賞を授与', summary: '長年の競技実績と地域のスポーツ文化発展への貢献が評価されました。' }
                }
            ],
            US: [
                {
                    id: 'km-us-1', topic: 'science', source: 'NASA Science (중등 요약)', date: '2026-12-18',
                    ko: { title: 'NASA 화성 탐사선 퍼서비어런스, 예제로 분화구에서 독특한 지질 암석 분석', summary: '화성 탐사선이 촬영한 줄무늬 암석은 수십억 년 전 화성의 호수 환경과 광물 형성 과정을 밝히는 핵심 단서로 천체지질학계의 관심을 모으고 있습니다.' },
                    en: { title: 'NASA Perseverance Rover Analyzes Unique Layered Rock in Jezero Crater', summary: 'Planetary geologists are studying mineral bands captured by the rover to reconstruct Mars’s ancient watery climate.' },
                    ja: { title: 'NASA探査車パーサヴィアランス、火星ジェゼロ・クレーターで特殊な岩石を分析', summary: '数十億年前の火星の水環境と鉱物形成を探る重要なデータが得られました。' }
                },
                {
                    id: 'km-us-2', topic: 'environment', source: '청소년 지구환경 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '미국 국립공원 연구팀, 인공지능 음향 센서로 야생 조류 이동 경로 추적', summary: '숲 곳곳에 설치한 친환경 음향 센서와 인공지능 분석을 활용해 철새 이동 시기와 생물다양성 변화를 정밀 관측하고 있습니다.' },
                    en: { title: 'U.S. Park Scientists Use AI Sound Sensors to Map Migratory Birds', summary: 'Eco-acoustic networks record seasonal bird calls to monitor biodiversity across national forests.' },
                    ja: { title: '米国立公園の研究チーム、AI音響センサーで渡り鳥の移動経路を解析', summary: '森に設置した音響センサーで野鳥の生態と生物多様性の変化を追跡しています。' }
                }
            ],
            AU: [
                {
                    id: 'km-au-1', topic: 'environment', source: '청소년 지구환경 리포트', date: '2026-12-18',
                    ko: { title: '호주 해양 생물학자들, 그레이트 배리어 리프 산호 복원 프로젝트 성과 공유', summary: '유네스코 세계자연유산인 산호초 생태계를 지키기 위해 열에 강한 산호 종을 배양하고 지속가능한 해양 보호 구역을 확대하는 연구가 진전되고 있습니다.' },
                    en: { title: 'Australian Marine Biologists Expand Great Barrier Reef Coral Restoration', summary: 'Scientists are cultivating heat-resilient corals to strengthen biodiversity across this UNESCO World Heritage ecosystem.' },
                    ja: { title: 'オーストラリアの海洋学者、グレートバリアリーフのサンゴ再生計画を拡大', summary: 'ユネスコ世界自然遺産の生態系を守るため、高温に強いサンゴの育成研究が進んでいます。' }
                },
                {
                    id: 'km-au-2', topic: 'science', source: '청소년 우주·과학 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '호주 서부 사막 전파망원경 기지, 먼 은하의 전파 신호 관측 확대', summary: '전파 간섭이 적은 호주 내륙 사막에서 국제 천문학자들이 차세대 전파망원경 배열로 초기 우주의 별 탄생 과정을 연구하고 있습니다.' },
                    en: { title: 'Outback Radio Telescopes in Australia Map Signals from Distant Galaxies', summary: 'Quiet desert skies allow international astronomers to study how early stars and galaxies formed.' },
                    ja: { title: 'オーストラリア砂漠の電波望遠鏡群、遠方銀河の信号観測を拡大', summary: '電波干渉の少ない内陸部で初期宇宙の星形成を探る国際観測が進んでいます。' }
                }
            ],
            BR: [
                {
                    id: 'km-br-1', topic: 'environment', source: '청소년 지구환경 리포트', date: '2026-12-18',
                    ko: { title: '브라질 아마존 열대우림, 인공위성 데이터로 산림 생물다양성 실시간 보호', summary: '인공위성과 현지 연구팀이 협력해 열대우림의 탄소중립 기여도를 측정하고 희귀 동식물 서식지를 지속가능하게 보전하는 프로젝트가 확대되고 있습니다.' },
                    en: { title: 'Brazil Uses Satellite Mapping to Protect Amazon Biodiversity', summary: 'Space-based forest monitoring helps researchers track carbon balance and protect rare Amazonian species.' },
                    ja: { title: 'ブラジル、衛星データ活用でアマゾンの生物多様性保全を強化', summary: '人工衛星と現地研究チームの連携により、熱帯雨林の持続可能な保護が進んでいます。' }
                },
                {
                    id: 'km-br-2', topic: 'science', source: '청소년 과학·에너지 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '브라질 대학 연구팀, 사탕수수 부산물로 친환경 생분해 포장재 개발', summary: '농업 부산물을 재활용해 자연에서 빠르게 분해되는 바이오 플라스틱 소재를 만드는 지속가능한 자원 순환 연구가 성과를 내고 있습니다.' },
                    en: { title: 'Brazilian Scientists Turn Sugarcane Fiber into Biodegradable Packaging', summary: 'University researchers created compostable plant-fiber materials to reduce single-use plastic waste.' },
                    ja: { title: 'ブラジルの研究チーム、サトウキビ繊維から生分解性包装材を開発', summary: '農業副産物を活用したプラスチック代替素材の研究が持続可能な社会づくりに貢献しています。' }
                }
            ],
            DE: [
                {
                    id: 'km-de-1', topic: 'environment', source: '청소년 에너지·과학 리포트', date: '2026-12-18',
                    ko: { title: '독일, 풍력·태양광 재생에너지 발전 비중 확대와 청소년 과학 경진대회', summary: '독일 전역의 중·고등학생들이 에너지 전환(Energiewende)을 주제로 소형 풍력 발전기와 탄소중립 도시 모델을 설계하는 과학 대회가 열렸습니다.' },
                    en: { title: 'German Youth Science Fair Showcases Wind and Solar Innovation', summary: 'Middle and high school teams engineered mini wind turbines and carbon-neutral city models across Germany.' },
                    ja: { title: 'ドイツの中高生科学コンテスト、風力・太陽光の再生可能エネルギー模型を発表', summary: '脱炭素社会の実現に向けた若い世代のエネルギー研究が注目を集めています。' }
                },
                {
                    id: 'km-de-2', topic: 'culture', source: '청소년 문화탐구 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '독일 바우하우스 건축 유산, 친환경 목조 학교 설계로 현대적 재해석', summary: '기능과 아름다움을 조화시킨 독일 현대 건축 전통이 오늘날 에너지 효율이 높은 지속가능한 학교 건물 디자인으로 이어지고 있습니다.' },
                    en: { title: 'Germany’s Bauhaus Design Legacy Inspires Eco-Friendly Timber Schools', summary: 'Architects combine classic functional design with low-carbon timber construction for modern classrooms.' },
                    ja: { title: 'ドイツ・バウハウスの建築理念、環境にやさしい木造校舎設計へ継承', summary: '機能美と省エネルギーを両立した持続可能な学校建築が注目を集めています。' }
                }
            ],
            EG: [
                {
                    id: 'km-eg-1', topic: 'culture', source: '청소년 세계사·문화 리포트', date: '2026-12-18',
                    ko: { title: '이집트 대박물관, 디지털 3D 복원 기술로 고대 나일 문명 유물 전시 확대', summary: '고고학자들이 비파괴 스캔과 3D 모델링 기술로 고대 이집트 문화유산을 정밀 보존하며 전 세계 학생들에게 온라인 학습 자료를 공개하고 있습니다.' },
                    en: { title: 'Grand Egyptian Museum Expands 3D Digital Heritage Preservation', summary: 'Archaeologists use non-invasive 3D scanning to preserve ancient Nile artifacts for global student education.' },
                    ja: { title: '大エジプト博物館、3Dデジタル技術で古代ナイル文明の文化遺産を保存・公開', summary: '非破壊スキャン技術を活用し、世界の学生が学べるデジタル展示が広がっています。' }
                },
                {
                    id: 'km-eg-2', topic: 'environment', source: '청소년 에너지·과학 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '이집트 벤반 태양광 단지, 사막 햇빛으로 청정 재생에너지 생산 선도', summary: '아스완 인근 사막의 풍부한 일조량을 활용해 수백만 가구에 전력을 공급하는 초대형 태양광 발전 단지가 탄소중립 모델로 주목받고 있습니다.' },
                    en: { title: 'Egypt’s Benban Solar Park Turns Desert Sunlight into Clean Power', summary: 'One of Africa’s largest renewable solar complexes supplies clean electricity while supporting climate education.' },
                    ja: { title: 'エジプト・ベンバン太陽光発電所、砂漠の日射で大規模な再生可能エネルギーを供給', summary: 'アフリカ最大級の太陽光発電施設が脱炭素とクリーン電力のモデルとなっています。' }
                }
            ],
            SG: [
                {
                    id: 'km-sg-1', topic: 'sports', source: '청소년 스포츠·기술 리포트', date: '2026-12-18',
                    ko: { title: '싱가포르 청소년 개발자, 전국 700여 곳 체육관 기구 안내 앱 직접 제작', summary: '싱가포르의 한 십 대 학생이 시민들의 건강한 생활 체육을 돕기 위해 지역 체육 시설 정보를 한눈에 정리한 앱을 개발해 호평을 받고 있습니다.' },
                    en: { title: 'Singapore Teen Builds Fitness App Mapping 700+ Local Gyms', summary: 'A student developer cataloged equipment across Singapore community gyms to make everyday sports more accessible.' },
                    ja: { title: 'シンガポールの10代開発者、国内700以上のジムを案内するアプリを制作', summary: '身近なスポーツ習慣を応援するため、地域の運動施設情報をまとめたアプリが話題です。' }
                },
                {
                    id: 'km-sg-2', topic: 'environment', source: '청소년 환경·도시 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '싱가포르 수직 정원 건축, 도심 열섬 현상 낮추는 친환경 생태 도시 실험', summary: '건물 외벽에 열대 식물을 심어 실내 온도를 낮추고 도시 생물다양성을 높이는 싱가포르의 지속가능한 건축 기법이 세계 도시들의 관심을 모으고 있습니다.' },
                    en: { title: 'Singapore’s Vertical Forest Buildings Cool Urban Streets Naturally', summary: 'Plant-covered facades lower building temperatures and create green corridors for urban birds and pollinators.' },
                    ja: { title: 'シンガポールの垂直庭園建築、都市の暑さを和らげる環境デザイン', summary: '建物壁面の緑化によって省エネと都市の生物多様性向上を両立する取り組みが広がっています。' }
                }
            ],
            IN: [
                {
                    id: 'km-in-1', topic: 'science', source: '청소년 우주·과학 리포트', date: '2026-12-18',
                    ko: { title: '인도 우주연구기구(ISRO), 학생 참여형 초소형 위성 교육 프로그램 확대', summary: '인도 전국의 중·고교 과학 동아리가 직접 기상·환경 관측용 초소형 위성을 설계하고 발사 과정을 배우는 우주 교육 프로젝트가 주목받고 있습니다.' },
                    en: { title: 'India’s ISRO Expands Student CubeSat Space Science Program', summary: 'School science teams across India design miniature weather and environmental satellites with space agency mentors.' },
                    ja: { title: 'インド宇宙研究機関(ISRO)、学生参加型の超小型衛星教育プログラムを拡大', summary: '気象や環境を観測する小型衛星を学生自身が設計する科学教育が広がっています。' }
                },
                {
                    id: 'km-in-2', topic: 'environment', source: '청소년 지구환경 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '인도 라자스탄 지역, 전통 빗물 저장 시설 복원으로 지속가능한 수자원 관리', summary: '수백 년 된 전통 계단식 우물과 현대 수문학 기술을 결합해 건조 기후에서 빗물을 효율적으로 저장·활용하는 생태 프로젝트가 확산되고 있습니다.' },
                    en: { title: 'Indian Communities Restore Historic Stepwells for Rainwater Conservation', summary: 'Blending traditional architecture with modern hydrology helps arid towns store monsoon rainwater sustainably.' },
                    ja: { title: 'インドの伝統的階段井戸を再生、雨水を活かす持続可能な水管理', summary: '歴史的な知恵と現代科学を組み合わせ、乾燥地域の水資源を守る取り組みが進んでいます。' }
                }
            ],
            FR: [
                {
                    id: 'km-fr-1', topic: 'environment', source: '청소년 환경·도시 리포트', date: '2026-12-18',
                    ko: { title: '프랑스 파리, 자전거 도로 확충과 도심 녹지 조성으로 친환경 도시 전환 가속', summary: '파리시가 학교 주변 보행 안전 거리를 늘리고 도심 숲을 가꾸어 탄소중립과 지속가능한 생태 도시 모델을 만들어 가고 있습니다.' },
                    en: { title: 'Paris Expands Green School Streets and Urban Bike Networks', summary: 'Creating car-free school zones and pocket forests supports cleaner air and sustainable city life in Paris.' },
                    ja: { title: 'フランス・パリ、学校周辺の緑化と自転車網整備で環境都市づくりを推進', summary: '都市の緑地拡大と安全な通学路づくりを通じて持続可能な街づくりが進んでいます。' }
                },
                {
                    id: 'km-fr-2', topic: 'science', source: '청소년 과학탐구 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '프랑스 해양연구소, 심해 생물다양성 관측하는 저소음 무인 탐사정 공개', summary: '빛이 닿지 않는 심해 생태계를 교란하지 않고 산호와 희귀 해양 생물을 고해상도로 촬영하는 친환경 해양 탐사 기술이 소개되었습니다.' },
                    en: { title: 'French Oceanographers Unveil Quiet Deep-Sea Explorer Vehicle', summary: 'Low-noise underwater drones allow scientists to study fragile deep-ocean ecosystems without disturbing wildlife.' },
                    ja: { title: 'フランスの海洋研究所、深海の生物多様性を静かに観測する無人探査機を公開', summary: '深海生物への影響を抑えながら高精細に生態を観察する新技術が注目されています。' }
                }
            ],
            KE: [
                {
                    id: 'km-ke-1', topic: 'environment', source: '청소년 지구환경 리포트', date: '2026-12-18',
                    ko: { title: '케냐, 지열·풍력 등 청정 재생에너지로 전력의 80% 이상 생산 선도', summary: '동아프리카 리프트밸리의 풍부한 지열 자원을 활용해 케냐가 아프리카 대륙의 탄소중립과 지속가능한 에너지 전환 모범 사례로 꼽히고 있습니다.' },
                    en: { title: 'Kenya Leads Africa with Over 80% Clean Renewable Electricity', summary: 'Geothermal energy from the Great Rift Valley powers homes and schools with low-carbon electricity.' },
                    ja: { title: 'ケニア、地熱・風力など再生可能エネルギーで電力の8割超を供給', summary: '大地溝帯の地熱資源を活かした脱炭素の取り組みがアフリカ各地から注目されています。' }
                },
                {
                    id: 'km-ke-2', topic: 'science', source: '청소년 과학·환경 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '케냐 야생동물 보호 연구진, 인공지능 카메라로 사바나 생물다양성 모니터링', summary: '태양광으로 작동하는 야생 카메라와 인공지능 영상 판독 기술로 코끼리와 기린의 이동 경로를 분석해 생태 통로를 안전하게 보호하고 있습니다.' },
                    en: { title: 'Kenyan Conservationists Track Savanna Wildlife with Solar AI Cameras', summary: 'Solar-powered sensors help biologists map elephant and giraffe migration corridors to protect ecosystems.' },
                    ja: { title: 'ケニアの保護研究チーム、太陽光AIカメラでサバンナの野生動物を観測', summary: 'ゾウやキリンの移動経路を解析し、安全な生態回廊を守る取り組みが広がっています。' }
                }
            ],
            GB: [
                {
                    id: 'km-gb-1', topic: 'environment', source: 'BBC Science & Environment (중등 요약)', date: '2026-12-18',
                    ko: { title: '영국 웨일스, 하천·해양 생태계 보전 위해 플라스틱 물티슈 판매 금지 시행', summary: '미세 플라스틱 오염을 줄이고 강과 바다의 생물다양성을 보호하기 위해 웨일스가 영국 최초로 플라스틱 함유 물티슈 규제를 도입했습니다.' },
                    en: { title: 'Wales Enforces UK’s First Ban on Plastic-Containing Wet Wipes', summary: 'The environmental policy targets microplastic river pollution to protect aquatic biodiversity.' },
                    ja: { title: '英国ウェールズ、マイクロプラスチック削減へプラスチック製ウェットティッシュを禁止', summary: '河川や海洋の生物多様性を守る環境政策として英国初の規制が始まりました。' }
                },
                {
                    id: 'km-gb-2', topic: 'science', source: '청소년 과학·에너지 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '영국 북해 해상풍력 발전, 해저 생태계와 공존하는 인공 어초 연구 확대', summary: '대규모 해상풍력 터빈 기초 구조물 주변에 해양 생물이 서식할 수 있는 친환경 인공 어초를 조성해 재생에너지와 생태계 보전을 함께 추진하고 있습니다.' },
                    en: { title: 'UK Offshore Wind Farms Test Eco-Reefs to Boost Marine Biodiversity', summary: 'Engineers and marine biologists design turbine bases that double as shelters for North Sea fish and crustaceans.' },
                    ja: { title: '英国の洋上風力発電所、海の生態系を育む人工魚礁との共生研究を拡大', summary: '再生可能エネルギーの発電と海洋生物多様性の保全を両立させる新設計が注目されています。' }
                }
            ],
            CN: [
                {
                    id: 'km-cn-1', topic: 'environment', source: '청소년 지구환경 리포트', date: '2026-12-18',
                    ko: { title: '중국 서부 고비 사막 태양광·녹화 프로젝트, 생태계 복원과 재생에너지 결합', summary: '태양광 패널 아래 그늘을 활용해 사막 식물을 키우고 토양 수분을 유지하는 친환경 녹화 모델이 지속가능한 사막화 방지 사례로 연구되고 있습니다.' },
                    en: { title: 'Desert Solar Farms in Western China Pair Clean Energy with Reforestation', summary: 'Shade beneath solar panels reduces evaporation and helps drought-tolerant plants restore desert ecosystems.' },
                    ja: { title: '中国西部の砂漠太陽光発電、パネル下の緑化で砂漠化防止と再エネを両立', summary: 'パネルの日陰を活かして植物を育て、生態系回復とクリーン電力生産を組み合わせる研究が進んでいます。' }
                },
                {
                    id: 'km-cn-2', topic: 'science', source: '청소년 과학탐구 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '중국 천문학계, 세계 최대 단일 구경 전파망원경 FAST로 펄서 관측 기록 경신', summary: '구이저우성 자연 분지에 설치된 초대형 전파망원경이 우주의 중성자별 신호를 정밀 관측하며 국제 천체물리학 연구 데이터를 공유하고 있습니다.' },
                    en: { title: 'China’s Giant FAST Radio Telescope Expands Deep-Space Pulsar Catalog', summary: 'Astronomers use the massive dish in Guizhou to detect distant pulsars and share findings globally.' },
                    ja: { title: '中国の巨大電波望遠鏡FAST、遠方パルサーの観測データ記録を更新', summary: '貴州省の自然地形を活かした望遠鏡が宇宙の中性子星研究に大きく貢献しています。' }
                }
            ],
            CA: [
                {
                    id: 'km-ca-1', topic: 'environment', source: '청소년 지구환경 리포트', date: '2026-12-18',
                    ko: { title: '캐나다 해양보호 과학자들, 북대서양 고래 보호 위해 스마트 선박 속도 안내 도입', summary: '수중 음향 부표와 인공지능 탐지 시스템으로 멸종위기 고래 출현을 실시간 파악해 안전한 바다 서식지를 지키는 해양 보전 기술이 확대되고 있습니다.' },
                    en: { title: 'Canada Uses Acoustic Buoys and AI to Protect North Atlantic Whales', summary: 'Underwater hydrophones alert ships when endangered whales are nearby, safeguarding marine biodiversity.' },
                    ja: { title: 'カナダの海洋科学者、水中音響センサーとAIで北大西洋のクジラを保護', summary: 'リアルタイム検知によって絶滅危惧種のクジラが安全に回遊できる海を守っています。' }
                },
                {
                    id: 'km-ca-2', topic: 'science', source: '청소년 우주·과학 리포트', date: KIDS_REVIEW_DATE,
                    ko: { title: '캐나다 우주 로봇팔 ‘캐나다암3’, 차세대 달 궤도 정거장 임무 준비 박차', summary: '인공지능 자율 제어 기능을 갖춘 차세대 우주 로봇팔이 국제 달 탐사 정거장의 유지·보수와 과학 실험을 지원할 예정입니다.' },
                    en: { title: 'Canada’s Next-Generation Canadarm3 Prepares for Lunar Orbit Mission', summary: 'The AI-assisted robotic arm will inspect and service future international space stations orbiting the Moon.' },
                    ja: { title: 'カナダの次世代宇宙ロボットアーム「カナダアーム3」、月軌道基地任務へ準備加速', summary: 'AI自律制御を備えたロボットアームが国際的な月探査計画を支えます。' }
                }
            ]
        }
    };

    // 6. 키즈 모드 전용 세계 탐험 5선 (성인 5선과 완전 분리!)
    const KIDS_WORLD_TOP5 = {
        elem: [
            { articleId: 'ke-us-1', code: 'US', lat: 38.9072, lng: -77.0369, ko: '화성 탐사선, 신기한 줄무늬 바위 발견!', en: 'Mars Rover Spots Striped Rock!', ja: '火星探査車が珍しいしま模様の岩を発見！' },
            { articleId: 'ke-au-1', code: 'AU', lat: -35.2809, lng: 149.1300, ko: '코알라를 위해 유칼립투스 1만 그루 심기', en: '10,000 Trees Planted for Koalas', ja: 'コアラのためにユーカリ1万本を植樹' },
            { articleId: 'ke-jp-1', code: 'JP', lat: 35.6762, lng: 139.6503, ko: '홋카이도 눈밭에 돌아온 두루미 가족', en: 'Cranes Return to Snowy Hokkaido', ja: '北海道の湿原にタンチョウが帰ってきた' },
            { articleId: 'ke-sg-1', code: 'SG', lat: 1.3521, lng: 103.8198, ko: '도시 강변에 사는 수달 가족 보호 표지판', en: 'Friendly Signs Protect City Otters', ja: '街の川辺のカワウソを守る案内板' },
            { articleId: 'ke-eg-1', code: 'EG', lat: 30.0444, lng: 31.2357, ko: '카이로 박물관 어린이 상형문자 체험관', en: 'Kids Hieroglyphics Workshop in Cairo', ja: 'カイロ博物館のヒエログリフ体験' },
            { articleId: 'ke-fr-1', code: 'FR', lat: 48.8566, lng: 2.3522, ko: '파리 어린이 과학·예술 체험 축제 열려', en: 'Paris Hosts Kids Science & Art Festival', ja: 'パリで子ども科学・アート体験祭りを開催' },
            { articleId: 'ke-kr-1', code: 'KR', lat: 37.5665, lng: 126.9780, ko: '서울 도심 겨울 철새 관찰 어린이 교실', en: 'Seoul Kids Winter Bird-Watching Class', ja: 'ソウル都心で冬の渡り鳥観察教室' }
        ],
        middle: [
            { articleId: 'km-kr-1', code: 'KR', lat: 37.5665, lng: 126.9780, ko: '한국 해양 로봇 연구진, AI 기반 해양 미세 플라스틱 모니터링 기술 개발', en: 'Korean Marine Robotics Team Tracks Ocean Microplastics with AI', ja: '韓国の海洋ロボット研究チーム、AIで海洋マイクロプラスチックを監視' },
            { articleId: 'km-ke-1', code: 'KE', lat: -1.2921, lng: 36.8219, ko: '케냐, 지열·풍력 청정 재생에너지 80% 선도', en: 'Kenya Powers 80%+ with Clean Renewables', ja: 'ケニア、再生可能エネルギー電力8割超' },
            { articleId: 'km-br-1', code: 'BR', lat: -15.7975, lng: -47.8919, ko: '인공위성으로 아마존 생물다양성 실시간 보전', en: 'Satellites Guard Amazon Biodiversity', ja: '衛星データでアマゾンの生物多様性を保護' },
            { articleId: 'km-gb-1', code: 'GB', lat: 51.5074, lng: -0.1278, ko: '영국 웨일스, 플라스틱 물티슈 판매 금지 시행', en: 'Wales Bans Plastic Wet Wipes for Rivers', ja: '英国ウェールズ、プラ入りウェットティッシュ禁止' },
            { articleId: 'km-in-1', code: 'IN', lat: 28.6139, lng: 77.2090, ko: '인도 ISRO, 학생 참여형 초소형 위성 교육 확대', en: 'India Expands Student CubeSat Program', ja: 'インドISRO、学生参加型の小型衛星教育を拡大' },
            { articleId: 'km-de-1', code: 'DE', lat: 52.5200, lng: 13.4050, ko: '독일 청소년 태양광·수소 에너지 실험 교실 확대', en: 'Germany Expands Youth Solar & Hydrogen Labs', ja: 'ドイツで青少年向け太陽光・水素実験教室を拡大' },
            { articleId: 'km-us-1', code: 'US', lat: 38.9072, lng: -77.0369, ko: 'NASA 퍼서비어런스, 화성 고대 호수 암석 분석', en: 'NASA Rover Studies Ancient Mars Lake Rock', ja: 'NASA探査車、火星の古代湖の岩石を分析' }
        ]
    };

    // 7. 지구본 나라 찾기 미션 (초등 / 중등 데이터 완전 분리!)
    const KIDS_GLOBE_MISSIONS = {
        elem: [
            { code: 'AU', ko: '🦘 캥거루와 코알라가 살고, 수도가 캔버라인 남반구 나라는 어디일까요?', en: '🦘 Which southern country is home to kangaroos and koalas, with Canberra as its capital?', ja: '🦘 カンガルーやコアラが暮らし、首都がキャンベラの国はどこでしょう？' },
            { code: 'JP', ko: '🦩 두루미와 종이접기로 유명하고, 수도가 도쿄인 이웃 나라는 어디일까요?', en: '🦩 Which island nation has Tokyo as its capital and is famous for origami?', ja: '🦩 首都が東京で、折り紙やタンチョウで有名な島国はどこでしょう？' },
            { code: 'BR', ko: '🐆 아마존 열대우림과 재규어가 살고, 축구를 사랑하는 남아메리카 최대 국가는?', en: '🐆 Which is the largest country in South America, home to the Amazon rainforest?', ja: '🐆 アマゾンの熱帯雨林が広がる南アメリカ最大の国はどこでしょう？' },
            { code: 'EG', ko: '🐪 피라미드와 나일강이 있고, 수도가 카이로인 아프리카 북동부 나라는?', en: '🐪 Which country has the pyramids, the Nile River, and Cairo as its capital?', ja: '🐪 ピラミッドとナイル川があり、首都がカイロの国はどこでしょう？' },
            { code: 'FR', ko: '🐓 에펠탑이 있는 파리가 수도이고 "봉주르!"라고 인사하는 유럽 나라는?', en: '🐓 Which European country says "Bonjour!" and has Paris as its capital?', ja: '🐓 「ボンジュール！」とあいさつし、首都がパリのヨーロッパの国は？' },
            { code: 'KE', ko: '🦁 기린과 사자가 뛰노는 사바나 국립공원이 있고 수도가 나이로비인 나라는?', en: '🦁 Which East African country has Nairobi as its capital and famous savanna parks?', ja: '🦁 首都がナイロビで、キリンやライオンの国立公園で有名な国は？' },
            { code: 'IN', ko: '🐅 벵골호랑이가 살고 "나마스테!"라고 인사하며 수도가 뉴델리인 나라는?', en: '🐅 Which country greets with "Namaste!" and has New Delhi as its capital?', ja: '🐅 「ナマステ！」とあいさつし、首都がニューデリーの国はどこでしょう？' },
            { code: 'CN', ko: '🐼 귀여운 자이언트판다의 고향이고 수도가 베이징인 나라는 어디일까요?', en: '🐼 Which country is home to the giant panda and has Beijing as its capital?', ja: '🐼 ジャイアントパンダの故郷で、首都が北京の国はどこでしょう？' }
        ],
        middle: [
            { code: 'DE', ko: '🦅 라인강이 흐르고 재생에너지 전환을 선도하며 수도가 베를린인 중앙유럽 국가는?', en: '🦅 Which Central European nation leads renewable energy transition with Berlin as its capital?', ja: '🦅 ベルリンを首都とし、再生可能エネルギー転換を進める中央ヨーロッパの国は？' },
            { code: 'SG', ko: '🦦 말레이반도 끝자락에 위치한 도시국가로, 수달과 정원 도시로 유명한 아시아 국가는?', en: '🦦 Which Southeast Asian city-state at the tip of the Malay Peninsula is known as the Garden City?', ja: '🦦 マレー半島南端の都市国家で、庭園都市として知られるアジアの国は？' },
            { code: 'PE', ko: '🦙 안데스 산맥의 유네스코 유산 마추픽추가 있고 수도가 리마인 남아메리카 국가는?', en: '🦙 Which South American country is home to Machu Picchu in the Andes, with Lima as its capital?', ja: '🦙 アンデス山脈のマチュピチュがあり、首都がリマの南米の国は？' },
            { code: 'IS', ko: '🦊 지열 에너지와 오로라, 북극여우로 유명하며 수도가 레이캬비크인 북대서양 섬나라는?', en: '🦊 Which North Atlantic island nation runs on geothermal energy and has Reykjavik as its capital?', ja: '🦊 地熱エネルギーとオーロラで知られ、首都がレイキャビクの島国は？' },
            { code: 'NZ', ko: '🐦 날지 못하는 키위새의 고향이며 "키아 오라!"로 인사하고 수도가 웰링턴인 나라는?', en: '🐦 Which Pacific nation says "Kia ora!", is home to the kiwi bird, and has Wellington as its capital?', ja: '🐦 キーウィの故郷で「キアオラ！」とあいさつし、首都がウェリントンの国は？' },
            { code: 'CA', ko: '🦫 단풍잎 국기와 비버가 상징이며 세계에서 두 번째로 넓은 나라(수도: 오타와)는?', en: '🦫 Which is the world’s second-largest country, symbolized by the maple leaf and beaver (Capital: Ottawa)?', ja: '🦫 カエデの葉とビーバーが象徴で、首都がオタワの世界第2位の面積の国は？' },
            { code: 'ZA', ko: '🐘 아프리카 대륙 최남단에 위치하며 행정 수도가 프리토리아인 나라는?', en: '🐘 Which nation sits at the southern tip of Africa with Pretoria as its administrative capital?', ja: '🐘 アフリカ大陸最南端に位置し、行政首都がプレトリアの国は？' },
            { code: 'NO', ko: '🦌 피오르 해안과 백야, 순록으로 유명하며 수도가 오슬로인 북유럽 국가는?', en: '🦌 Which Nordic country is famed for fjords and reindeer, with Oslo as its capital?', ja: '🦌 フィヨルドとトナカイで知られ、首都がオスロの北欧の国は？' }
        ]
    };

    // 8. 다국어 기본 단어장 (인사·감사·친구 + 발음)
    const KIDS_WORD_PACKS = {
        ko: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: '안녕하세요', pronKo: '안녕하세요', pronEn: 'An-nyeong-ha-se-yo', pronJa: 'アンニョンハセヨ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: '감사합니다', pronKo: '감사합니다', pronEn: 'Gam-sa-ham-ni-da', pronJa: 'カムサハムニダ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: '친구', pronKo: '친구', pronEn: 'Chin-gu', pronJa: 'チング' }
        ],
        ja: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'こんにちは', pronKo: '곤니치와', pronEn: 'Kon-ni-chi-wa', pronJa: 'こんにちは' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'ありがとう', pronKo: '아리가토', pronEn: 'A-ri-ga-to', pronJa: 'ありがとう' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'ともだち', pronKo: '토모다치', pronEn: 'To-mo-da-chi', pronJa: 'ともだち' }
        ],
        en: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Hello!', pronKo: '헬로', pronEn: 'Hel-lo', pronJa: 'ハロー' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Thank you', pronKo: '땡큐', pronEn: 'Thank yoo', pronJa: 'サンキュー' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Friend', pronKo: '프렌드', pronEn: 'Frend', pronJa: 'フレンド' }
        ],
        fr: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Bonjour', pronKo: '봉주르', pronEn: 'Bohn-zhoor', pronJa: 'ボンジュール' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Merci', pronKo: '메르시', pronEn: 'Mer-see', pronJa: 'メルシー' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Ami', pronKo: '아미', pronEn: 'Ah-mee', pronJa: 'アミ' }
        ],
        de: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Hallo', pronKo: '할로', pronEn: 'Hah-loh', pronJa: 'ハロー' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Danke', pronKo: '당케', pronEn: 'Dahn-keh', pronJa: 'ダンケ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Freund', pronKo: '프로인트', pronEn: 'Froynt', pronJa: 'フロイント' }
        ],
        pt: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Olá', pronKo: '올라', pronEn: 'Oh-lah', pronJa: 'オラー' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Obrigado', pronKo: '오브리가두', pronEn: 'Oh-bree-gah-doo', pronJa: 'オブリガード' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Amigo', pronKo: '아미구', pronEn: 'Ah-mee-goo', pronJa: 'アミーゴ' }
        ],
        es: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: '¡Hola!', pronKo: '올라', pronEn: 'Oh-lah', pronJa: 'オラ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Gracias', pronKo: '그라시아스', pronEn: 'Grah-syahs', pronJa: 'グラシアス' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Amigo', pronKo: '아미고', pronEn: 'Ah-mee-goh', pronJa: 'アミーゴ' }
        ],
        ar: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'مرحباً', pronKo: '마르하반', pronEn: 'Mar-ha-ban', pronJa: 'マルハバン' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'شكراً', pronKo: '슈크란', pronEn: 'Shook-ran', pronJa: 'シュクラン' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'صديق', pronKo: '사디크', pronEn: 'Sa-deek', pronJa: 'サディーク' }
        ],
        hi: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'नमस्ते', pronKo: '나마스테', pronEn: 'Na-mas-te', pronJa: 'ナマステ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'धन्यवाद', pronKo: '단야바드', pronEn: 'Dhan-ya-vaad', pronJa: 'ダンニャワード' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'दोस्त', pronKo: '도스트', pronEn: 'Dohst', pronJa: 'ドースト' }
        ],
        'zh-CN': [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: '你好', pronKo: '니하오', pronEn: 'Nee-how', pronJa: 'ニーハオ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: '谢谢', pronKo: '셰셰', pronEn: 'Shyeh-shyeh', pronJa: 'シェイシェイ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: '朋友', pronKo: '펑요우', pronEn: 'Pung-yoh', pronJa: 'ポンヨウ' }
        ],
        uk: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Привіт', pronKo: '프리빗', pronEn: 'Pry-veet', pronJa: 'プリヴィート' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Дякую', pronKo: '댜쿠유', pronEn: 'Dya-koo-yoo', pronJa: 'ヂャークユ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Друг', pronKo: '드루흐', pronEn: 'Drooh', pronJa: 'ドルーフ' }
        ],
        it: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Ciao', pronKo: '차오', pronEn: 'Chow', pronJa: 'チャオ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Grazie', pronKo: '그라치에', pronEn: 'Graht-syeh', pronJa: 'グラッツェ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Amico', pronKo: '아미코', pronEn: 'Ah-mee-koh', pronJa: 'アミーコ' }
        ],
        ru: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Привет', pronKo: '프리벳', pronEn: 'Pree-vyet', pronJa: 'プリヴェット' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Спасибо', pronKo: '스파시바', pronEn: 'Spah-see-bah', pronJa: 'スパシーバ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Друг', pronKo: '드루크', pronEn: 'Droog', pronJa: 'ドルーク' }
        ],
        pl: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Cześć', pronKo: '체시치', pronEn: 'Cheshch', pronJa: 'チェシチ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Dziękuję', pronKo: '젱쿠예', pronEn: 'Jen-koo-yeh', pronJa: 'ジェンクイェ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Przyjaciel', pronKo: '프시야첼', pronEn: 'Pshih-yah-chel', pronJa: 'プシヤチェル' }
        ],
        nl: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Hallo', pronKo: '할로', pronEn: 'Hah-loh', pronJa: 'ハロー' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Dank je', pronKo: '당크 여', pronEn: 'Dahnk yuh', pronJa: 'ダンキュ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Vriend', pronKo: '프린트', pronEn: 'Vreent', pronJa: 'フリーント' }
        ],
        sv: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Hej', pronKo: '헤이', pronEn: 'Hey', pronJa: 'ヘイ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Tack', pronKo: '탁', pronEn: 'Tahk', pronJa: 'タック' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Vän', pronKo: '벤', pronEn: 'Ven', pronJa: 'ヴェン' }
        ],
        no: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Hei', pronKo: '헤이', pronEn: 'Hey', pronJa: 'ヘイ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Takk', pronKo: '탁', pronEn: 'Tahk', pronJa: 'タック' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Venn', pronKo: '벤', pronEn: 'Ven', pronJa: 'ヴェン' }
        ],
        fi: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Moi', pronKo: '모이', pronEn: 'Moy', pronJa: 'モイ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Kiitos', pronKo: '키토스', pronEn: 'Kee-tohs', pronJa: 'キートス' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Ystävä', pronKo: '위스태배', pronEn: 'Oos-tah-vah', pronJa: 'ユスタヴァ' }
        ],
        da: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Hej', pronKo: '하이', pronEn: 'Hi', pronJa: 'ハイ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Tak', pronKo: '탁', pronEn: 'Tahk', pronJa: 'タック' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Ven', pronKo: '벤', pronEn: 'Ven', pronJa: 'ヴェン' }
        ],
        el: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Γεια σου', pronKo: '야수', pronEn: 'Yah-soo', pronJa: 'ヤース' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Ευχαριστώ', pronKo: '에프하리스토', pronEn: 'Ef-ha-ree-stoh', pronJa: 'エフハリスト' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Φίλος', pronKo: '필로스', pronEn: 'Fee-lohs', pronJa: 'フィロス' }
        ],
        tr: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Merhaba', pronKo: '메르하바', pronEn: 'Mer-ha-ba', pronJa: 'メルハバ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Teşekkürler', pronKo: '테셰퀴를레르', pronEn: 'Teh-shek-koor-ler', pronJa: 'テシェキュルレル' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Arkadaş', pronKo: '아르카다시', pronEn: 'Ar-kah-dash', pronJa: 'アルカダシュ' }
        ],
        vi: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Xin chào', pronKo: '신짜오', pronEn: 'Sin chow', pronJa: 'シンチャオ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Cảm ơn', pronKo: '깜언', pronEn: 'Kahm uhn', pronJa: 'カムオン' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Bạn bè', pronKo: '반베', pronEn: 'Bahn beh', pronJa: 'バンベー' }
        ],
        th: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'สวัสดี', pronKo: '사와디', pronEn: 'Sa-wat-dee', pronJa: 'サワディー' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'ขอบคุณ', pronKo: '콥쿤', pronEn: 'Khop-khun', pronJa: 'コップクン' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'เพื่อน', pronKo: '프언', pronEn: 'Phuean', pronJa: 'プアン' }
        ],
        id: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Halo', pronKo: '할로', pronEn: 'Hah-loh', pronJa: 'ハロー' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Terima kasih', pronKo: '뜨리마 까시', pronEn: 'Te-ree-mah kah-see', pronJa: 'テリマカシ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Teman', pronKo: '뜨만', pronEn: 'Te-mahn', pronJa: 'トゥマン' }
        ],
        ms: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Helo', pronKo: '헬로', pronEn: 'He-loh', pronJa: 'ヘロー' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Terima kasih', pronKo: '뜨리마 까시', pronEn: 'Te-ree-mah kah-see', pronJa: 'テリマカシ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Kawan', pronKo: '까완', pronEn: 'Kah-wahn', pronJa: 'カワン' }
        ],
        tl: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Kamusta', pronKo: '카무스타', pronEn: 'Ka-moos-ta', pronJa: 'カムスタ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Salamat', pronKo: '살라맛', pronEn: 'Sa-la-mat', pronJa: 'サラマット' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Kaibigan', pronKo: '카이비간', pronEn: 'Ka-ee-bee-gan', pronJa: 'カイビガン' }
        ],
        sw: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Jambo', pronKo: '잠보', pronEn: 'Jahm-boh', pronJa: 'ジャンボ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Asante', pronKo: '아산테', pronEn: 'Ah-sahn-teh', pronJa: 'アサンテ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Rafiki', pronKo: '라피키', pronEn: 'Rah-fee-kee', pronJa: 'ラフィキ' }
        ],
        he: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'שלום', pronKo: '샬롬', pronEn: 'Sha-lohm', pronJa: 'シャローム' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'תודה', pronKo: '토다', pronEn: 'Toh-dah', pronJa: 'トダ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'חבר', pronKo: '하베르', pronEn: 'Kha-ver', pronJa: 'ハヴェル' }
        ],
        cs: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Ahoj', pronKo: '아호이', pronEn: 'Ah-hoy', pronJa: 'アホイ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Děkuji', pronKo: '뎨쿠이', pronEn: 'Dyeh-koo-yee', pronJa: 'ジェクイ' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Kamarád', pronKo: '카마라트', pronEn: 'Kah-mah-rahd', pronJa: 'カマラード' }
        ],
        hu: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Szia', pronKo: '시어', pronEn: 'See-ah', pronJa: 'シア' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Köszönöm', pronKo: '쾨쇠뇜', pronEn: 'Kuh-suh-nuhm', pronJa: 'クスヌム' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Barát', pronKo: '버라트', pronEn: 'Bah-raht', pronJa: 'バラート' }
        ],
        ro: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Bună', pronKo: '부너', pronEn: 'Boo-nuh', pronJa: 'ブナ' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Mulțumesc', pronKo: '물추메스크', pronEn: 'Mool-tsoo-mesk', pronJa: 'ムルツメスク' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Prieten', pronKo: '프리에텐', pronEn: 'Pree-eh-ten', pronJa: 'プリエテン' }
        ],
        mn: [
            { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: 'Сайн байна уу', pronKo: '사인 바이노', pronEn: 'Sain bai-noo', pronJa: 'サインバイノー' },
            { meaning: { ko: '고마워요', en: 'Thank you', ja: 'ありがとう' }, word: 'Баярлалаа', pronKo: '바야를랄라', pronEn: 'Ba-yar-la-laa', pronJa: 'バヤルララー' },
            { meaning: { ko: '친구', en: 'Friend', ja: '友だち' }, word: 'Найз', pronKo: '나이즈', pronEn: 'Naiz', pronJa: 'ナイズ' }
        ]
    };

    // 9. 신고된 기사 로컬 차단 관리
    function getReportedIds() {
        try { return new Set(JSON.parse(localStorage.getItem(KIDS_REPORTED_KEY) || '[]')); }
        catch (e) { return new Set(); }
    }
    function markArticleReported(articleId) {
        const set = getReportedIds();
        if (articleId) set.add(String(articleId));
        try { localStorage.setItem(KIDS_REPORTED_KEY, JSON.stringify([...set])); } catch (e) {}
    }

    // 10. 화이트리스트 주제 분류 함수 (데이터 단계에서 엄격 판정)
    function isSafeForKidsTier(title, summary, tier) {
        const t = tier === 'middle' ? 'middle' : 'elem';
        const combined = `${title || ''} ${summary || ''}`;
        if (!combined.trim()) return false;
        if (KIDS_BLOCK_REGEX.test(combined)) return false;
        return KIDS_ALLOW_TOPIC_REGEX[t].test(combined);
    }

    // 11. 쉬운 요약 재작성 + 어려운 용어 툴팁 마크업 생성 (XSS 안전)
    function escapeHtmlSafe(str) {
        return String(str || '')
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function decodeKidsEntities(str) {
        return String(str || '')
            .replace(/&quot;|&#34;/gi, '"')
            .replace(/&#39;|&#x27;|&apos;|&#8217;/gi, "'")
            .replace(/&#8220;|&#8221;/g, '"')
            .replace(/&#8211;|&#8212;/g, '—')
            .replace(/&nbsp;/gi, ' ')
            .replace(/&lt;/gi, '<').replace(/&gt;/gi, '>')
            .replace(/&amp;/gi, '&')
            .replace(/&#(\d+);/g, (_, n) => String.fromCharCode(parseInt(n, 10)));
    }

    function normalizeKidsTitle(t) {
        return decodeKidsEntities(String(t || ''))
            .toLowerCase()
            .replace(/[^\p{L}\p{N}\s]/gu, ' ')
            .replace(/\s+/g, ' ')
            .trim();
    }

    function areKidsTitlesDuplicate(t1, t2) {
        const a = normalizeKidsTitle(t1);
        const b = normalizeKidsTitle(t2);
        if (!a || !b) return false;
        if (a === b) return true;
        if (a.length >= 14 && b.length >= 14 && (a.includes(b) || b.includes(a))) return true;
        const tokA = new Set(a.split(' ').filter(w => w.length >= 2));
        const tokB = new Set(b.split(' ').filter(w => w.length >= 2));
        if (tokA.size === 0 || tokB.size === 0) return false;
        let inter = 0;
        for (const w of tokA) if (tokB.has(w)) inter++;
        const jaccard = inter / (tokA.size + tokB.size - inter);
        return jaccard >= 0.45 || (inter >= 4 && inter / Math.min(tokA.size, tokB.size) >= 0.65);
    }

    function dedupRepeatedClauses(text, title = '') {
        let s = String(text || '').trim();
        if (!s) return '';
        // 0. 마침표 없이 제목이 요약 맨 앞에 바로 붙어 반복된 경우 우선 제거 (예: TIME for Kids "A Place for Puppets There's...")
        const rawT = String(title || '').trim();
        if (rawT.length >= 6 && s.toLowerCase().startsWith(rawT.toLowerCase())) {
            s = s.slice(rawT.length).replace(/^[\s:：\-–—.|·•]+/, '').trim();
        }
        // 1. 같은 단어 또는 2~3어절 구절이 연달아 반복되는 번역/RSS 잡음 정리
        s = s.replace(/([가-힣A-Za-z0-9]{2,12})\s+\1(?=[\s.,!?]|$)/gi, '$1');
        s = s.replace(/([가-힣A-Za-z0-9]{2,10}\s+[가-힣A-Za-z0-9]{2,10})\s+\1(?=[\s.,!?]|$)/gi, '$1');
        // 2. 첫 문장이 제목과 중복되는 경우 제거
        const normT = normalizeKidsTitle(title);
        if (normT && normT.length >= 8) {
            const parts = s.split(/(?<=[.!?다요。])\s+/);
            if (parts.length > 1 && areKidsTitlesDuplicate(parts[0], title)) {
                s = parts.slice(1).join(' ').trim();
            }
        }
        // 3. 연속·중복 문장 제거
        const sents = s.split(/(?<=[.!?。])\s+/).filter(Boolean);
        const unique = [];
        for (const sent of sents) {
            const trimmed = sent.trim();
            if (!trimmed) continue;
            if (unique.some(prev => normalizeKidsTitle(prev) === normalizeKidsTitle(trimmed))) continue;
            unique.push(trimmed);
        }
        return unique.join(' ').trim();
    }

    function fixKidsKoreanSpacing(text) {
        let out = String(text || '');
        // 항목 8: Google 번역 한국어 붙여쓰기(예: 음악이있었습니다 -> 음악이 있었습니다, 조직인Raise -> 조직인 Raise)·숫자/괄호·잘림 잡음 정리
        out = out
            .replace(/([가-힣])(이|가|도|은|는|만)(있|없)(습|었|는|을|어|다|게)/g, '$1$2 $3$4')
            .replace(/([가-힣]{2,})(에서|으로|에게|까지|부터)(있|없|열|진행|발견|시작|만들)/g, '$1$2 $3')
            .replace(/([가-힣])([A-Z][A-Za-z]{2,})/g, '$1 $2')
            .replace(/([.!?])([가-힣A-Za-z])/g, '$1 $2')
            .replace(/,([가-힣A-Za-z])/g, ', $1')
            .replace(/([A-Za-z0-9)\]"'’”」』])\s+(은|는|이|가|을|를|의|와|과|로|으로|도|만|에서|부터|까지|에게|에)(?=[\s.,!?:;'"”’」』)]|$)/g, '$1$2')
            .replace(/(\d)\s+(년|월|일|시|분|개|명|건|배|%)(\b|[\s.,!?]|$)/g, '$1$2$3')
            .replace(/\s+영형\s*$/g, '')
            .replace(/\s*[\[(]\s*$/g, '')
            .replace(/\s+([.,!?;:])/g, '$1')
            .replace(/\s{2,}/g, ' ')
            .trim();
        return out;
    }

    function fixGluedCamelWords(text) {
        const keepBrands = new Set([
            'youtube','iphone','ipad','ipod','openai','chatgpt','spacex','github','macbook',
            'javascript','typescript','linkedin','tiktok','wordpress','playstation','powerpoint',
            'deepmind','oneplus','cubesat','starlink','airbus','skynews','bbci','newshour'
        ]);
        return String(text || '').replace(/\b([A-Za-z]*[a-z])([A-Z][a-z]{2,}[A-Za-z]*)\b/g, (full, left, right) => {
            if (keepBrands.has(full.toLowerCase())) return full;
            return `${left} ${right}`;
        });
    }

    function simplifySummaryText(text, tier, title = '') {
        let s = decodeKidsEntities(String(text || ''))
            .replace(/<\/(?:p|div|li|h[1-6]|tr)>/gi, ' ')
            .replace(/<br\s*\/?>/gi, ' ')
            .replace(/<[^>]+>/g, ' ')
            .replace(/https?:\/\/\S+/gi, ' ')
            .replace(/\[\s*(?:\.\.\.|…|\+\s*\d+\s*chars?)\s*\]/gi, ' ')
            // 항목 9/17: NASA APOD 메뉴·저자/날짜 바이라인·TIME for Kids 사이트 크롬·더보기 상용구 완전 제거
            .replace(/APOD\s+Science\s+APOD[\s\S]{0,240}?(?:Discuss|Astronomy\s+Picture\s+of\s+the\s+Day)/gi, ' ')
            .replace(/Today['’]s\s+APOD\s+Archive\s+Submissions\s+Index\s+Search\s+Calendar\s+RSS\s+Education\s+About\s+Discuss/gi, ' ')
            .replace(/^\s*Written\s+by\s+.{2,110}?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+\d{1,2},?\s+\d{4}\s*/i, '')
            .replace(/^\s*By\s+[A-Z][a-z]+(?:\s+[A-Z][a-z.]+){1,4}\s*(?:[|,·—–-]\s*|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.?\s+\d{1,2},?\s+\d{4}\s*)/i, '')
            .replace(/\b(skip\s+to\s+(main\s+)?content|read\s+more|continue\s+reading|subscribe\s+now|sign\s+up\s+for[^.]*\.?|share\s+this|follow\s+us|image\s+caption|media\s+caption|explore\s+nasa|time\s+for\s+kids\s+menu|all\s+rights\s+reserved|click\s+here\s+to[^.]*\.?|the\s+post\s+.{1,80}\s+appeared\s+first\s+on[^.]*\.?|더\s*읽기|계속\s*읽기|자세히\s*보기)\b/gi, ' ')
            .replace(/(?:^|\s)(?:home|news|science|videos?|photos?|menu|search|about|contact|archive|submissions|calendar|rss|education|discuss)(?:\s*[|›»>\/\s]\s*(?:home|news|science|videos?|photos?|menu|search|about|contact|archive|submissions|calendar|rss|education|discuss)){2,}/gi, ' ')
            .replace(/^\([^)]+=\s*[^)]+\)\s*[^=]{1,20}=\s*/g, '')
            .replace(/^(\[[^\]]+\]|【[^】]+】)\s*/g, '')
            .replace(/\s+/g, ' ')
            .trim();
        s = fixGluedCamelWords(s);
        // 항목 8: NASA NIAC 연구자명 + 소속 기관 + Background and Motivation 머리말 정리 (대문자 고유명사 시작만 매칭!)
        s = s.replace(/^(?:[A-Z][A-Za-zÀ-ÿ.'-]{1,22}\s+){2,3}(?:[A-Z][A-Za-z0-9,&.'\s-]{2,65}\b(?:Corporation|Corp\.?|Inc\.?|Co\.?|LLC|University|Institute|Laboratory|Lab|College|Center|Technologies|Aerospace|Research)(?:,\s*[A-Z][A-Za-z\s-]+)?)\s*(?:Background\s+and\s+Motivation\s*)?/, '').trim();
        if (/^(none|null|n\/a|na|undefined|없음|-|\.+|…)$/i.test(s)) return '';
        s = dedupRepeatedClauses(s, title);
        if (/[가-힣]/.test(s)) s = fixKidsKoreanSpacing(s);

        const trimAtCleanBoundary = (rawCut) => {
            let w = String(rawCut || '').trim();
            const lastSpace = w.lastIndexOf(' ');
            if (lastSpace > w.length * 0.5) w = w.slice(0, lastSpace);
            // 항목 8: 숫자·통화·단위 중간 절단 방지 (예: "14 ", "1,500" 잘림 시 앞 어절 경계로 안전 후퇴)
            for (let guard = 0; guard < 2; guard++) {
                w = w.replace(/[,;:\-–—(\[{'"‘“\s]+$/g, '')
                    .replace(/\s+(?:및|등|또|그|이|한|의|을|를|에|에서|으로|와|과|은|는|가|도|a|an|the|of|to|in|for|on|with|and|or|by|at|from)$/gi, '')
                    .replace(/\s+[$€£₩]?\d[\d,.\-]*$/g, '')
                    .replace(/\s+[A-Za-z]$/g, '')
                    .replace(/[,;:\-–—.…\s]+$/g, '')
                    .trim();
            }
            return w ? (w + '…') : '';
        };

        const maxLen = tier === 'elem' ? 160 : 230;
        if (s.length > maxLen) {
            const cut = s.slice(0, maxLen);
            let sentEnd = -1;
            const endMatches = [...cut.matchAll(/(?:[.!?。]|다\.|요\.)(?=\s|$)/g)];
            if (endMatches.length > 0) {
                const last = endMatches[endMatches.length - 1];
                const idx = last.index + last[0].length;
                if (idx >= maxLen * 0.45) sentEnd = idx;
            }
            s = sentEnd > 0 ? cut.slice(0, sentEnd).trim() : trimAtCleanBoundary(cut);
        } else if (s.length >= 60 && !/[.!?。"'”’」』…)\]]$/.test(s)) {
            // 원문 RSS가 단어 중간에서 잘려 온 경우(예: "fresh rock surfac") 깔끔히 단어 경계 + 말줄임표 정리!
            const hasKo = /[가-힣]/.test(s);
            const koComplete = /(?:다|요|음|임|됨|함|니다|했어요|됐어요|있어요|열렸어요|배웠어요|전해졌어요|입니다|습니다)$/.test(s);
            if ((hasKo && !koComplete) || (!hasKo && /[A-Za-z]$/.test(s))) {
                s = trimAtCleanBoundary(s);
            }
        }
        return s;
    }

    // 항목 17 & 9: NASA·우주 과학 고유명사 오역 교정 + 한국어 띄어쓰기 후처리
    function fixKidsScienceProperNouns(translated, original, targetLang) {
        let out = String(translated || '');
        if (targetLang !== 'ko') return out;
        const orig = String(original || '');
        if (/\bperseverance\b/i.test(orig)) {
            out = out.replace(/인내심|인내/g, '퍼서비어런스');
        }
        if (/\bcuriosity\b/i.test(orig) && /\b(mars|rover|nasa|space)\b/i.test(orig)) {
            out = out.replace(/호기심/g, '큐리오시티');
        }
        if (/\bingenuity\b/i.test(orig) && /\b(mars|helicopter|nasa|rover)\b/i.test(orig)) {
            out = out.replace(/독창성/g, '인저뉴이티');
        }
        if (/\bjezero\b/i.test(orig)) out = out.replace(/제제로/g, '예제로');
        out = out.replace(/비밀언어/g, '비밀 언어');
        return fixKidsKoreanSpacing(out);
    }

    // 항목 12: 본문 문장 흐름을 끊지 않고 깔끔한 하단 용어 풀이 칩 바(.kids-glossary-row)로 분리!
    function annotateGlossaryHtml(plainText, tier) {
        const t = tier === 'middle' ? 'middle' : 'elem';
        const dict = KIDS_GLOSSARY[t] || KIDS_GLOSSARY.elem;
        let proseHtml = escapeHtmlSafe(plainText);
        const terms = Object.keys(dict).sort((a, b) => b.length - a.length);
        const found = [];
        const usedTokens = [];
        for (const term of terms) {
            const safeTerm = escapeHtmlSafe(term);
            const isAscii = /^[a-z0-9-]+$/i.test(safeTerm);
            const rx = isAscii
                ? new RegExp(`\\b(${safeTerm.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})\\b`, 'i')
                : new RegExp(`(${safeTerm.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`);
            if (rx.test(proseHtml)) {
                const token = `@@KMARK_${usedTokens.length}@@`;
                const tip = escapeHtmlSafe(dict[term]);
                proseHtml = proseHtml.replace(rx, (m) => {
                    usedTokens.push(`<span class="kids-term-mark">${m}</span>`);
                    found.push({ label: m, tip });
                    return token;
                });
            }
        }
        usedTokens.forEach((mark, i) => {
            proseHtml = proseHtml.replace(`@@KMARK_${i}@@`, mark);
        });
        if (found.length === 0) return proseHtml;
        const chipsHtml = found.map(f =>
            `<button type="button" class="kids-term-chip" data-tip="${f.tip}" onclick="toggleKidsTermTip(this)">💡 ${f.label}<sup>?</sup></button>`
        ).join('');
        return `${proseHtml}<div class="kids-glossary-row">${chipsHtml}</div>`;
    }

    // 12. 연령 단계별 데이터 조회 (성인 API 완전 배제 + 항목 12 중복 TIME 기사 제거!)
    const liveRssCache = {};
    async function fetchWhitelistedKidsRss(tier) {
        const t = tier === 'middle' ? 'middle' : 'elem';
        if (liveRssCache[t]) return liveRssCache[t];
        const feeds = KIDS_WHITELIST_RSS[t] || [];
        const rawPool = [];
        await Promise.all(feeds.map(async (feed) => {
            try {
                const url = `https://api.rss2json.com/v1/api.json?rss_url=${encodeURIComponent(feed.url)}`;
                const ac = typeof AbortController !== 'undefined' ? new AbortController() : null;
                const timer = ac ? setTimeout(() => ac.abort(), 3500) : null;
                let res;
                try {
                    res = await fetch(url, ac ? { signal: ac.signal } : undefined);
                } finally {
                    if (timer) clearTimeout(timer);
                }
                if (!res.ok) return;
                const data = await res.json();
                if (!data || data.status !== 'ok' || !Array.isArray(data.items)) return;
                for (const it of data.items.slice(0, 10)) {
                    const cleanTitle = decodeKidsEntities(String(it.title || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim());
                    if (/^APOD\s*:/i.test(cleanTitle)) continue; // 항목 9: NASA APOD 메뉴형 자동 인덱스 항목 제외
                    const cleanDesc = simplifySummaryText(it.description || it.content || '', t, cleanTitle);
                    if (!cleanTitle || cleanDesc.length < 24 || !isSafeForKidsTier(cleanTitle, cleanDesc, t)) continue;
                    rawPool.push({
                        id: `rss-${t}-${feed.id}-${normalizeKidsTitle(cleanTitle).slice(0, 28)}`,
                        country: feed.country,
                        topic: feed.topic,
                        source: feed.name,
                        date: String(it.pubDate || KIDS_REVIEW_DATE).slice(0, 10),
                        rawTitle: cleanTitle,
                        rawSummary: cleanDesc,
                        isLiveRss: true
                    });
                }
            } catch (e) {}
        }));
        // 항목 9: 동시 응답 순서 변동 제거 — 정렬 후 중복 제거해 새로고침해도 100% 동일 순서 유지!
        rawPool.sort((a, b) => String(b.date || '').localeCompare(String(a.date || '')) || String(a.id || '').localeCompare(String(b.id || '')));
        const all = [];
        const seenTitles = [];
        for (const item of rawPool) {
            if (seenTitles.some(prev => areKidsTitlesDuplicate(prev, item.rawTitle))) continue;
            seenTitles.push(item.rawTitle);
            all.push(item);
        }
        liveRssCache[t] = all;
        return all;
    }

    async function getKidsArticles(countryCode, tier, targetLang, translateFn) {
        const t = tier === 'middle' ? 'middle' : 'elem';
        const cc = String(countryCode || '').toUpperCase();
        const langKey = (targetLang === 'ko' || targetLang === 'ja') ? targetLang : 'en';
        const reported = getReportedIds();

        const originLabels = {
            curated: { ko: '📘 학습용 큐레이션', en: '📘 Curated Learning Story', ja: '📘 学習用キュレーション' },
            live_rss: { ko: '📡 검수된 외신 RSS', en: '📡 Vetted RSS Feed', ja: '📡 検収済みRSS記事' }
        };
        const curatedSourceNames = {
            elem: { ko: 'WorldMapIssue 초등 학습 자료', en: 'WorldMapIssue Kids Learning', ja: 'WorldMapIssue 小学生学習教材' },
            middle: { ko: 'WorldMapIssue 중등 학습 자료', en: 'WorldMapIssue Youth Learning', ja: 'WorldMapIssue 中学生学習教材' }
        };

        // A. 해당 국가에 연결된 화이트리스트 실시간 검수 RSS (항목 12: 중복 기사 제거!)
        const liveItems = (await fetchWhitelistedKidsRss(t))
            .filter(it => it.country === cc && !reported.has(it.id));

        const results = [];
        const keptTitles = [];
        for (const it of liveItems) {
            if (results.length >= 2) break;
            if (keptTitles.some(prev => areKidsTitlesDuplicate(prev, it.rawTitle))) continue;
            let title = it.rawTitle;
            let summary = it.rawSummary;
            if (targetLang !== 'en' && typeof translateFn === 'function') {
                try {
                    const [trT, trS] = await translateFn([title, summary], targetLang, 'en');
                    if (trT) title = fixKidsScienceProperNouns(trT, it.rawTitle, targetLang);
                    if (trS) summary = fixKidsScienceProperNouns(trS, it.rawSummary, targetLang);
                } catch (e) {}
            }
            if (keptTitles.some(prev => areKidsTitlesDuplicate(prev, title))) continue;
            const simp = simplifySummaryText(summary, t, title);
            keptTitles.push(it.rawTitle, title);
            results.push({
                id: it.id,
                tier: t,
                topic: it.topic,
                originType: 'live_rss',
                originBadge: originLabels.live_rss[langKey] || originLabels.live_rss.en,
                source: it.source,
                date: it.date,
                dateKind: 'rss_pub',
                title,
                summary: simp,
                summaryHtml: annotateGlossaryHtml(simp, t),
                verified: true
            });
        }

        // B. 연령 단계별 검수 큐레이션 학습 자료 (실시간 기사와 중복되지 않게 필터링!)
        const curated = ((CURATED_KIDS_ARTICLES[t] && CURATED_KIDS_ARTICLES[t][cc]) || [])
            .filter(item => !reported.has(item.id))
            .map(item => {
                const pack = item[langKey] || item.en || item.ko;
                const simp = simplifySummaryText(pack.summary, t, pack.title);
                return {
                    id: item.id,
                    tier: t,
                    topic: item.topic,
                    originType: 'curated',
                    originBadge: originLabels.curated[langKey] || originLabels.curated.en,
                    source: curatedSourceNames[t][langKey] || curatedSourceNames[t].en,
                    date: (item.date === '2026-12-18' || item.date === '2026-12-17') ? KIDS_REVIEW_DATE : item.date,
                    dateKind: 'curated_review',
                    title: pack.title,
                    summary: simp,
                    summaryHtml: annotateGlossaryHtml(simp, t),
                    verified: true
                };
            });

        // 항목 8: 키즈 5선(초등 #1 미국 등)에 등록된 대표 큐레이션 기사는 패널 첫 번째(1번)에 고정 배치!
        const top5Entry = (KIDS_WORLD_TOP5[t] || []).find(item => item.code === cc && item.articleId && !reported.has(item.articleId));
        const pinnedIdx = top5Entry ? curated.findIndex(c => c.id === top5Entry.articleId) : -1;
        const ordered = [];
        const usedTitles = [];
        if (pinnedIdx >= 0) {
            const pinnedItem = curated.splice(pinnedIdx, 1)[0];
            ordered.push(pinnedItem);
            usedTitles.push(pinnedItem.title);
        }
        for (const r of results) {
            if (ordered.length >= 3) break;
            if (usedTitles.some(prev => areKidsTitlesDuplicate(prev, r.title))) continue;
            ordered.push(r);
            usedTitles.push(r.title);
        }
        for (const c of curated) {
            if (ordered.length >= 3) break;
            if (usedTitles.some(prev => areKidsTitlesDuplicate(prev, c.title))) continue;
            ordered.push(c);
            usedTitles.push(c.title);
        }
        return ordered.slice(0, 3);
    }

    function getKidsTop5(tier, targetLang) {
        const t = tier === 'middle' ? 'middle' : 'elem';
        const langKey = (targetLang === 'ko' || targetLang === 'ja') ? targetLang : 'en';
        const reported = getReportedIds();
        // 항목 6 & 8c: 초등·중등 5선 완전 분리 + 신고된 기사는 키즈 5선에서도 즉시 제외하고 다음 검수 기사로 대체!
        return (KIDS_WORLD_TOP5[t] || KIDS_WORLD_TOP5.elem)
            .filter(item => !item.articleId || !reported.has(item.articleId))
            .slice(0, 5)
            .map(item => ({
                articleId: item.articleId || '',
                code: item.code,
                lat: item.lat,
                lng: item.lng,
                title: item[langKey] || item.en
            }));
    }

    function getKidsWordsForCountry(entry) {
        if (!entry) return KIDS_WORD_PACKS.en;
        const lang = entry.lang || 'en';
        const basePack = KIDS_WORD_PACKS[lang] || KIDS_WORD_PACKS[lang.split('-')[0]];
        if (basePack) return basePack;
        // 항목 21: 3단어 팩이 없는 희귀 언어는 영어를 섞지 않고 검증된 현지 인사말만 정직하게 표시!
        const greet = entry.facts && entry.facts.greeting;
        if (greet) {
            return [
                { meaning: { ko: '안녕', en: 'Hello', ja: 'こんにちは' }, word: greet.word, pronKo: greet.pronKo, pronEn: greet.pronEn, pronJa: greet.pronJa }
            ];
        }
        return KIDS_WORD_PACKS.en;
    }

    function getCapitalQuiz(tier, localNewsDataRef, targetLang, localizedNameFn) {
        const t = tier === 'middle' ? 'middle' : 'elem';
        const elemPool = ['KR','JP','US','FR','GB','DE','IT','ES','CN','AU','BR','EG','IN','SG','KE','CA','MX','TH','VN','TR'];
        const middlePool = [
            ...elemPool, 'AR','CL','PE','CO','NZ','ZA','NG','MA','ET','ID','MY','PH','PL','NL','BE','CH','SE','NO','FI','DK',
            'IS','IE','PT','GR','AT','CZ','HU','UA','SA','AE','QA','IL','TW','MN','NP','KZ','CU','CR','FJ','MT'
        ];
        const pool = (t === 'middle' ? middlePool : elemPool).filter(cc => localNewsDataRef[cc] && localNewsDataRef[cc].capital && localNewsDataRef[cc].capital !== '-');
        const answerCode = pool[Math.floor(Math.random() * pool.length)];
        const distractors = [];
        while (distractors.length < 3) {
            const cand = pool[Math.floor(Math.random() * pool.length)];
            if (cand !== answerCode && !distractors.includes(cand)) distractors.push(cand);
        }
        const options = [answerCode, ...distractors].sort(() => Math.random() - 0.5).map(cc => {
            const e = localNewsDataRef[cc];
            return {
                code: cc,
                capital: targetLang === 'ko' ? (e.capitalKo || e.capital) : e.capital
            };
        });
        const ansEntry = localNewsDataRef[answerCode];
        return {
            tier: t,
            answerCode,
            countryName: localizedNameFn(answerCode, targetLang === 'ko' ? ansEntry.countryName : ansEntry.enName),
            animal: ansEntry.facts && ansEntry.facts.animal,
            continent: ansEntry.facts && ansEntry.facts.continent,
            options
        };
    }

    function getGlobeMission(tier, targetLang, excludeCode) {
        const t = tier === 'middle' ? 'middle' : 'elem';
        const langKey = (targetLang === 'ko' || targetLang === 'ja') ? targetLang : 'en';
        const list = (KIDS_GLOBE_MISSIONS[t] || KIDS_GLOBE_MISSIONS.elem).filter(m => m.code !== excludeCode);
        const picked = list[Math.floor(Math.random() * list.length)] || KIDS_GLOBE_MISSIONS[t][0];
        return {
            tier: t,
            code: picked.code,
            prompt: picked[langKey] || picked.en
        };
    }

    const KIDS_POLICY_INFO = {
        reviewDate: KIDS_REVIEW_DATE,
        ko: {
            title: '🛡️ 키즈 모드 안전 필터 기준 및 검수 안내',
            reviewLabel: `최종 편집 검수일: ${KIDS_REVIEW_DATE}`,
            allowedTitle: '✅ 허용 주제 (화이트리스트)',
            allowedBody: '스포츠 · 문화 · 과학 · 우주 · 동물 · 환경 · 세계 축제 · 지리 학습',
            blockedTitle: '🚫 원천 차단 주제 및 외부 링크 차단',
            blockedBody: '전쟁 · 폭력 · 범죄 · 사건/사고 · 정치 갈등 · 성인/자극적 보도 · 쇼핑/광고 · 채팅/기분 투표 · 기사/유튜브 및 지도 하단 Mapbox·OpenStreetMap 외부 링크 전면 차단 (저작권 표기는 클릭 불가 텍스트로만 유지)',
            sourcesTitle: '📚 검수 출처 및 연령 분리',
            sourcesBody: '초등(8~12세)과 중등(13~15세)은 화면 숨김이 아닌 데이터 단계에서 완전히 분리된 검수 기사·화이트리스트 RSS(TIME for Kids, NASA, BBC Science)·퀴즈 풀을 사용합니다. 안전 기사가 없는 국가는 나라 학습 카드로 대체됩니다.'
        },
        en: {
            title: '🛡️ Kids Mode Safety Filter & Review Policy',
            reviewLabel: `Last Editorial Review: ${KIDS_REVIEW_DATE}`,
            allowedTitle: '✅ Whitelisted Topics Only',
            allowedBody: 'Sports · Culture · Science & Space · Animals · Environment · World Festivals · Geography',
            blockedTitle: '🚫 Excluded Topics & External Links',
            blockedBody: 'War · Violence · Crime · Political Conflict · Adult/Graphic News · Ads · Chat/Reactions · Article, YouTube, and bottom Mapbox/OpenStreetMap attribution external links are fully disabled (non-clickable copyright text only)',
            sourcesTitle: '📚 Vetted Sources & Data-Layer Age Tiers',
            sourcesBody: 'Elementary (8–12) and Middle (13–15) tiers run on completely separate datasets, whitelisted RSS feeds (TIME for Kids, NASA, BBC Science), glossaries, and quizzes. Countries without vetted stories show an educational Country Learning Card.'
        },
        ja: {
            title: '🛡️ キッズモード安全フィルター基準・検収情報',
            reviewLabel: `最終検収日: ${KIDS_REVIEW_DATE}`,
            allowedTitle: '✅ 許可テーマ（ホワイトリスト）',
            allowedBody: 'スポーツ・文化・科学・宇宙・動物・環境・世界の祭り・地理学習',
            blockedTitle: '🚫 分類段階で除外するテーマ・外部リンク遮断',
            blockedBody: '戦争・暴力・犯罪・政治対立・成人向けニュース・広告・チャット/反応・記事/YouTubeおよび地図下部のMapbox・OpenStreetMap外部リンクを完全遮断（著作権表記は非クリックテキストのみ表示）',
            sourcesTitle: '📚 検収ソースと年齢別データ分離',
            sourcesBody: '小学生（8〜12歳）と中学生（13〜15歳）は画面非表示ではなくデータ段階で完全分離された記事・ホワイトリストRSS・クイズを使用します。安全記事がない国は「国学習カード」で表示します。'
        }
    };

    function isBlockedTopic(query) {
        return Boolean(query && KIDS_BLOCK_REGEX.test(String(query)));
    }

    global.KidsDataLayer = {
        REVIEW_DATE: KIDS_REVIEW_DATE,
        POLICY: KIDS_POLICY_INFO,
        isBlockedTopic,
        isSafeForKidsTier,
        simplifySummaryText,
        fixKidsScienceProperNouns,
        annotateGlossaryHtml,
        getKidsArticles,
        getKidsTop5,
        getKidsWordsForCountry,
        getCapitalQuiz,
        getGlobeMission,
        markArticleReported,
        getReportedIds
    };
})(window);
