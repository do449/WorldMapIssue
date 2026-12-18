import { initializeApp } from "https://www.gstatic.com/firebasejs/10.7.1/firebase-app.js";
import {
    initializeFirestore, collection, addDoc, serverTimestamp, doc, increment, getDoc, setDoc
} from "https://www.gstatic.com/firebasejs/10.7.1/firebase-firestore.js";

const firebaseConfig = {
  apiKey: "AIzaSyAVBLZUmVLjIZP6s10hvol8EKjj3JKxyIw",
  authDomain: "worldmapissue.firebaseapp.com",
  projectId: "worldmapissue",
  storageBucket: "worldmapissue.firebasestorage.app",
  messagingSenderId: "784474143459",
  appId: "1:784474143459:web:043bc47c903042668d63d6"
};

const app = initializeApp(firebaseConfig);
const db = initializeFirestore(app, { experimentalAutoDetectLongPolling: true });

// Global State
let currentCountryCode = null;
let isCommunityMounted = false;
const LOCAL_VOTES_KEY = 'wmi_mood_votes_v2';
const LOCAL_COUNTS_KEY = 'wmi_mood_counts_v2';

function loadLocalMap(key) {
    try { return JSON.parse(localStorage.getItem(key) || '{}') || {}; }
    catch (e) { return {}; }
}
function saveLocalMap(key, obj) {
    try { localStorage.setItem(key, JSON.stringify(obj)); }
    catch (e) {}
}

window.currentCommunityLang = 'ko';
const COMM_UI_DICT = {
    'ko': {
        countryTitle: '지금 이 나라 뉴스의 분위기는?',
        hotLabel: '화제·뜨거움',
        hotDesc: '주목할 이슈가 많아요',
        sadLabel: '안타까움',
        sadDesc: '걱정되거나 무거운 소식이에요',
        hmmLabel: '생각할 거리',
        hmmDesc: '더 알아보고 싶은 소식이에요',
        votedStatus: '✓ "{label}" 투표가 반영되었습니다!',
        alreadyVoted: '✓ 이미 "{label}"에 참여하셨습니다.',
        votePrompt: '뉴스를 보고 느낀 분위기를 눌러 투표해 보세요.',
        chatRemovedNote: 'ℹ️ 자유 채팅·글로벌 라운지는 운영하지 않으며, 간편 분위기 투표만 제공합니다.'
    },
    'en': {
        countryTitle: 'How does the news here feel?',
        hotLabel: 'Trending',
        hotDesc: 'Major headlines & high attention',
        sadLabel: 'Concerning',
        sadDesc: 'Worrying or heavy news',
        hmmLabel: 'Thoughtful',
        hmmDesc: 'Interesting & worth following',
        votedStatus: '✓ Your "{label}" vote has been recorded!',
        alreadyVoted: '✓ You voted "{label}" for this country.',
        votePrompt: 'Tap a reaction to share your impression of today’s news.',
        chatRemovedNote: 'ℹ️ Open chat and lounge are intentionally disabled — quick mood voting only.'
    },
    'ja': {
        countryTitle: 'この国のニュースの雰囲気は？',
        hotLabel: '注目・話題',
        hotDesc: '大きな話題が集まっています',
        sadLabel: '心配・悲しい',
        sadDesc: '気がかりなニュースがあります',
        hmmLabel: '考えさせられる',
        hmmDesc: 'もっと詳しく知りたい内容です',
        votedStatus: '✓ 「{label}」の投票が反映されました！',
        alreadyVoted: '✓ 「{label}」に投票済みです。',
        votePrompt: 'ニュースを見て感じた雰囲気を選んで投票できます。',
        chatRemovedNote: 'ℹ️ チャット・ラウンジ機能は提供せず、雰囲気投票のみ運用しています。'
    },
    'zh-CN': {
        countryTitle: '这个国家今日新闻的氛围如何？',
        hotLabel: '热门关注',
        hotDesc: '备受瞩目的焦点话题',
        sadLabel: '令人担忧',
        sadDesc: '较为沉重或令人关切的消息',
        hmmLabel: '值得思考',
        hmmDesc: '值得进一步关注和了解',
        votedStatus: '✓ 已记录您的「{label}」投票！',
        alreadyVoted: '✓ 您已为该国投出「{label}」。',
        votePrompt: '点击下方按钮表达您对当地新闻的感受。',
        chatRemovedNote: 'ℹ️ 本站不开放自由聊天室，仅提供简洁的新闻氛围投票功能。'
    },
    'es': {
        countryTitle: '¿Cuál es el ambiente de las noticias aquí?',
        hotLabel: 'Tendencia',
        hotDesc: 'Temas destacados y de gran atención',
        sadLabel: 'Preocupante',
        sadDesc: 'Noticias delicadas o tristes',
        hmmLabel: 'Para reflexionar',
        hmmDesc: 'Interesante para seguir de cerca',
        votedStatus: '✓ ¡Tu voto "{label}" fue registrado!',
        alreadyVoted: '✓ Ya votaste "{label}" en este país.',
        votePrompt: 'Toca una reacción para compartir tu impresión.',
        chatRemovedNote: 'ℹ️ El chat libre está desactivado de forma intencional: solo votación rápida de ambiente.'
    }
};

function getUi() {
    return COMM_UI_DICT[window.currentCommunityLang] || COMM_UI_DICT['en'];
}

function getLabelForType(type, ui) {
    if (type === 'hot') return ui.hotLabel;
    if (type === 'sad') return ui.sadLabel;
    return ui.hmmLabel;
}

function canRenderCommunity() {
    if (window.isAdultContentAllowed) return Boolean(window.isAdultContentAllowed());
    if (window.isKidsModeActive && window.isKidsModeActive()) return false;
    return false; // Fail-closed before state restoration completes
}

export function initCommunity() {
    if (!canRenderCommunity()) {
        unmountCommunity();
        return;
    }
    mountCommunity();
    if (window.currentTargetLang) {
        updateCommunityLanguage(window.currentTargetLang);
    }
}

export function unmountCommunity() {
    isCommunityMounted = false;
    currentCountryCode = null;
    const slot = document.getElementById('modal-community-slot');
    if (slot) slot.innerHTML = '';
}

export function mountCommunity() {
    if (!canRenderCommunity()) {
        unmountCommunity();
        return;
    }
    const slot = document.getElementById('modal-community-slot');
    if (!slot) return;
    if (isCommunityMounted && slot.querySelector('.community-section')) return;

    const ui = getUi();
    slot.innerHTML = '';
    const commSection = document.createElement('div');
    commSection.className = 'community-section';
    commSection.innerHTML = `
        <div class="comm-header">
            <h4 class="comm-title" id="mood-vote-title">${ui.countryTitle}</h4>
            <div class="comm-reactions">
                <button class="react-btn" data-type="hot" type="button" title="${ui.hotDesc}" aria-label="${ui.hotLabel} - ${ui.hotDesc}">
                    <span class="react-top"><span class="react-emoji">🔥</span><span class="react-label" id="react-hot-label">${ui.hotLabel}</span></span>
                    <span class="react-desc" id="react-hot-desc">${ui.hotDesc}</span>
                    <span class="react-count" id="react-hot-count">0</span>
                </button>
                <button class="react-btn" data-type="sad" type="button" title="${ui.sadDesc}" aria-label="${ui.sadLabel} - ${ui.sadDesc}">
                    <span class="react-top"><span class="react-emoji">😢</span><span class="react-label" id="react-sad-label">${ui.sadLabel}</span></span>
                    <span class="react-desc" id="react-sad-desc">${ui.sadDesc}</span>
                    <span class="react-count" id="react-sad-count">0</span>
                </button>
                <button class="react-btn" data-type="hmm" type="button" title="${ui.hmmDesc}" aria-label="${ui.hmmLabel} - ${ui.hmmDesc}">
                    <span class="react-top"><span class="react-emoji">🤔</span><span class="react-label" id="react-hmm-label">${ui.hmmLabel}</span></span>
                    <span class="react-desc" id="react-hmm-desc">${ui.hmmDesc}</span>
                    <span class="react-count" id="react-hmm-count">0</span>
                </button>
            </div>
            <div class="mood-vote-status" id="mood-vote-status">${ui.votePrompt}</div>
            <div class="comm-policy-note" id="comm-policy-note">${ui.chatRemovedNote}</div>
        </div>
    `;
    slot.appendChild(commSection);
    isCommunityMounted = true;

    commSection.querySelectorAll('.react-btn').forEach(btn => {
        btn.addEventListener('click', () => handleMoodVote(btn.getAttribute('data-type')));
    });
}

async function handleMoodVote(type) {
    if (!currentCountryCode || !isCommunityMounted) return;
    if (!canRenderCommunity()) return;

    const ui = getUi();
    const label = getLabelForType(type, ui);
    const myVotes = loadLocalMap(LOCAL_VOTES_KEY);
    const prevVote = myVotes[currentCountryCode];

    const statusEl = document.getElementById('mood-vote-status');
    if (prevVote === type) {
        if (statusEl) {
            statusEl.innerText = ui.alreadyVoted.replace('{label}', label);
            statusEl.classList.add('confirmed');
        }
        return;
    }

    // Optimistic immediate UI reflection
    myVotes[currentCountryCode] = type;
    saveLocalMap(LOCAL_VOTES_KEY, myVotes);

    const localCounts = loadLocalMap(LOCAL_COUNTS_KEY);
    const ccCounts = localCounts[currentCountryCode] || { hot: 0, sad: 0, hmm: 0 };
    ccCounts[type] = (ccCounts[type] || 0) + 1;
    if (prevVote && ccCounts[prevVote] > 0) ccCounts[prevVote] -= 1;
    localCounts[currentCountryCode] = ccCounts;
    saveLocalMap(LOCAL_COUNTS_KEY, localCounts);

    const countSpan = document.getElementById(`react-${type}-count`);
    if (countSpan) countSpan.innerText = String(Math.max(ccCounts[type], (parseInt(countSpan.innerText, 10) || 0) + 1));
    if (prevVote) {
        const prevSpan = document.getElementById(`react-${prevVote}-count`);
        if (prevSpan) prevSpan.innerText = String(Math.max(0, (parseInt(prevSpan.innerText, 10) || 1) - 1));
    }

    syncVoteHighlight(type);
    const activeBtn = document.querySelector(`.react-btn[data-type="${type}"]`);
    if (activeBtn) {
        activeBtn.style.transform = "scale(1.06)";
        setTimeout(() => { activeBtn.style.transform = ""; }, 180);
    }

    const msg = ui.votedStatus.replace('{label}', label);
    if (statusEl) {
        statusEl.innerText = msg;
        statusEl.classList.add('confirmed');
    }
    if (window.showAppToast) window.showAppToast(msg);

    // Sync to Firestore in background (graceful offline handling)
    const docRef = doc(db, 'country_reactions', currentCountryCode);
    try {
        const updatePayload = { [type]: increment(1) };
        if (prevVote) updatePayload[prevVote] = increment(-1);
        await setDoc(docRef, updatePayload, { merge: true });
    } catch (e) {
        // Offline or network-blocked environments keep optimistic local state silently
    }
}

function syncVoteHighlight(votedType) {
    document.querySelectorAll('.react-btn').forEach(btn => {
        btn.classList.toggle('voted', btn.getAttribute('data-type') === votedType);
    });
}

export function openCountryCommunity(countryCode) {
    if (!canRenderCommunity()) {
        unmountCommunity();
        return;
    }
    if (!countryCode || countryCode === 'N/A') return;
    if (!isCommunityMounted) mountCommunity();

    currentCountryCode = countryCode;
    const ui = getUi();
    const myVotes = loadLocalMap(LOCAL_VOTES_KEY);
    const localCounts = loadLocalMap(LOCAL_COUNTS_KEY)[countryCode] || { hot: 0, sad: 0, hmm: 0 };
    const votedType = myVotes[countryCode] || '';

    const hotEl = document.getElementById('react-hot-count');
    const sadEl = document.getElementById('react-sad-count');
    const hmmEl = document.getElementById('react-hmm-count');
    if (hotEl) hotEl.innerText = String(localCounts.hot || 0);
    if (sadEl) sadEl.innerText = String(localCounts.sad || 0);
    if (hmmEl) hmmEl.innerText = String(localCounts.hmm || 0);

    syncVoteHighlight(votedType);
    const statusEl = document.getElementById('mood-vote-status');
    if (statusEl) {
        if (votedType) {
            statusEl.innerText = ui.alreadyVoted.replace('{label}', getLabelForType(votedType, ui));
            statusEl.classList.add('confirmed');
        } else {
            statusEl.innerText = ui.votePrompt;
            statusEl.classList.remove('confirmed');
        }
    }

    // Fetch Firestore counts
    const reactionsRef = doc(db, 'country_reactions', countryCode);
    getDoc(reactionsRef).then((docSnap) => {
        if (currentCountryCode !== countryCode || !isCommunityMounted) return;
        if (docSnap.exists()) {
            const data = docSnap.data();
            const h = Math.max(data.hot || 0, localCounts.hot || 0);
            const s = Math.max(data.sad || 0, localCounts.sad || 0);
            const m = Math.max(data.hmm || 0, localCounts.hmm || 0);
            if (hotEl) hotEl.innerText = String(h);
            if (sadEl) sadEl.innerText = String(s);
            if (hmmEl) hmmEl.innerText = String(m);
        }
    }).catch(() => {
        // Graceful offline fallback using local counts
    });
}

export async function submitKidsReport(report) {
    try {
        await addDoc(collection(db, 'kids_reports'), {
            ...report,
            createdAt: serverTimestamp()
        });
        return true;
    } catch (e) {
        return false;
    }
}

export function updateCommunityLanguage(lang) {
    window.currentCommunityLang = lang;
    if (!isCommunityMounted) return;
    const ui = COMM_UI_DICT[lang] || COMM_UI_DICT['en'];

    const titleEl = document.getElementById('mood-vote-title');
    if (titleEl) titleEl.innerText = ui.countryTitle;
    const noteEl = document.getElementById('comm-policy-note');
    if (noteEl) noteEl.innerText = ui.chatRemovedNote;
    const map = [
        ['react-hot-label', ui.hotLabel], ['react-hot-desc', ui.hotDesc],
        ['react-sad-label', ui.sadLabel], ['react-sad-desc', ui.sadDesc],
        ['react-hmm-label', ui.hmmLabel], ['react-hmm-desc', ui.hmmDesc]
    ];
    map.forEach(([id, txt]) => {
        const el = document.getElementById(id);
        if (el) el.innerText = txt;
    });
    const attrMap = {
        hot: [ui.hotLabel, ui.hotDesc],
        sad: [ui.sadLabel, ui.sadDesc],
        hmm: [ui.hmmLabel, ui.hmmDesc]
    };
    Object.entries(attrMap).forEach(([type, [lbl, desc]]) => {
        const btn = document.querySelector(`.react-btn[data-type="${type}"]`);
        if (btn) {
            btn.setAttribute('title', desc);
            btn.setAttribute('aria-label', `${lbl} - ${desc}`);
        }
    });
    const statusEl = document.getElementById('mood-vote-status');
    if (statusEl && currentCountryCode) {
        const votedType = loadLocalMap(LOCAL_VOTES_KEY)[currentCountryCode] || '';
        statusEl.innerText = votedType
            ? ui.alreadyVoted.replace('{label}', getLabelForType(votedType, ui))
            : ui.votePrompt;
    }
}

window.updateCommunityLanguage = updateCommunityLanguage;
window.unmountCommunity = unmountCommunity;
window.mountCommunity = mountCommunity;
window.submitKidsReport = submitKidsReport;
