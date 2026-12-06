import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'

const STRINGS = {
  en: {
    'chat.attach': 'Attach',
    'chat.removeFile': 'Remove file',
    'chat.fileTooLarge': 'Choose a file up to 4 MB.',
    'chat.documentHint': 'Job requirements only. PDF, JPG, PNG · Up to 4 MB and 3 pages. Text is sent to Gemini for comparison. Remove confidential details before sending.',
    'nav.about': 'About',
    'nav.skills': 'Skills',
    'nav.projects': 'Projects',
    'nav.experience': 'Experience',
    'nav.contact': 'Contact',
    'nav.menu': 'Menu',
    'hero.badge': 'Looking for AI / ML engineer roles',
    'hero.chat': 'Talk to my AI',
    'hero.github': 'GitHub',
    'hero.scroll': 'Scroll',
    'hero.hint': 'Drag to rotate · click any skill to ask my AI',
    'hero.hintTouch': 'Tap any skill to ask my AI',
    'ask.skill': 'What have you built with {x}?',
    'ask.group': 'Tell me about your {x} skills.',
    'ask.project': 'Tell me about the project "{x}".',
    'ask.projects': 'Which of your projects are you most proud of, and why?',
    'about.title': 'About me',
    'about.location': 'Based in',
    'skills.title': 'What I work with',
    'projects.title': 'Projects',
    'projects.all': 'See everything on GitHub',
    'projects.code': 'Code',
    'projects.live': 'Live',
    'projects.more': 'Read more',
    'projects.less': 'Show less',
    'projects.problem': 'Problem',
    'projects.pipeline': 'How it works',
    'projects.results': 'Data and results',
    'projects.role': 'My role',
    'projects.challenges': 'Challenges and fixes',
    'projects.empty': 'Projects will appear here once GitHub is connected.',
    'exp.title': 'Experience',
    'edu.title': 'Education',
    'contact.title': 'Get in touch',
    'contact.sub': 'Email or call, whichever is easier for you.',
    'contact.email': 'Email me',
    'contact.call': 'Call me',
    'footer.built': 'Built with React, Three.js, FastAPI, Gemini and a fine-tuned intent classifier.',
    'chat.open': 'Ask my AI',
    'chat.title': 'AI assistant',
    'chat.sub': 'Reads my profile and GitHub before answering',
    'chat.placeholder': 'Ask about my skills, projects, experience…',
    'chat.send': 'Send',
    'chat.stop': 'Stop',
    'chat.close': 'Close chat',
    'chat.hello': 'Hi! Ask about projects, skills, experience, or how to get in touch.',
    'chat.q1': 'What are your strongest ML skills?',
    'chat.q2': 'Tell me about your best project',
    'chat.q3': 'What did you do at your last job?',
    'chat.q4': 'Why should we hire you as an AI engineer?',
    'chat.error': 'Something went wrong. Please try again.',
    'tool.get_profile': 'Reading profile',
    'tool.list_github_repos': 'Listing GitHub repos',
    'tool.get_repo_readme': 'Reading README',
    'tool.classify': 'Topic',
    'tool.search': 'Searching profile',
    'lang.switch': 'ภาษาไทย',
  },
  th: {
    'chat.attach': 'แนบไฟล์',
    'chat.removeFile': 'เอาไฟล์ออก',
    'chat.fileTooLarge': 'เลือกไฟล์ขนาดไม่เกิน 4 MB ครับ',
    'chat.documentHint': 'ส่งเฉพาะเกณฑ์งาน รองรับ PDF, JPG, PNG ไม่เกิน 4 MB และ 3 หน้า ข้อความที่อ่านได้จะส่งให้ Gemini ช่วยเปรียบเทียบ กรุณานำข้อมูลลับออกก่อนส่ง',
    'nav.about': 'เกี่ยวกับ',
    'nav.skills': 'ทักษะ',
    'nav.projects': 'ผลงาน',
    'nav.experience': 'ประสบการณ์',
    'nav.contact': 'ติดต่อ',
    'nav.menu': 'เมนู',
    'hero.badge': 'กำลังหางานตำแหน่ง AI / ML Engineer',
    'hero.chat': 'คุยกับ AI ของผม',
    'hero.github': 'GitHub',
    'hero.scroll': 'เลื่อนลง',
    'hero.hint': 'ลากเพื่อหมุน · คลิกทักษะไหนก็ได้เพื่อถาม AI',
    'hero.hintTouch': 'แตะทักษะไหนก็ได้เพื่อถาม AI',
    'ask.skill': 'เคยใช้ {x} ทำอะไรบ้าง',
    'ask.group': 'เล่าเรื่องทักษะด้าน {x} ให้ฟังหน่อย',
    'ask.project': 'เล่าเรื่องโปรเจกต์ "{x}" ให้ฟังหน่อย',
    'ask.projects': 'ภูมิใจกับโปรเจกต์ไหนที่สุด เพราะอะไร',
    'about.title': 'เกี่ยวกับผม',
    'about.location': 'อยู่ที่',
    'skills.title': 'เครื่องมือที่ใช้',
    'projects.title': 'ผลงาน',
    'projects.all': 'ดูทั้งหมดบน GitHub',
    'projects.code': 'โค้ด',
    'projects.live': 'เดโม',
    'projects.more': 'อ่านเพิ่มเติม',
    'projects.less': 'ย่อลง',
    'projects.problem': 'ปัญหาที่แก้',
    'projects.pipeline': 'ขั้นตอนการทำงาน',
    'projects.results': 'ข้อมูลและผลลัพธ์',
    'projects.role': 'ส่วนที่ผมทำ',
    'projects.challenges': 'ปัญหาที่เจอและวิธีแก้',
    'projects.empty': 'ผลงานจะแสดงที่นี่เมื่อเชื่อม GitHub แล้ว',
    'exp.title': 'ประสบการณ์ทำงาน',
    'edu.title': 'การศึกษา',
    'contact.title': 'ติดต่อ',
    'contact.sub': 'ส่งอีเมลหรือโทรมาได้เลย',
    'contact.email': 'ส่งอีเมล',
    'contact.call': 'โทรหาผม',
    'footer.built': 'สร้างด้วย React, Three.js, FastAPI, Gemini และตัวแยกหมวดที่เทรนเอง',
    'chat.open': 'ถาม AI ของผม',
    'chat.title': 'ผู้ช่วย AI',
    'chat.sub': 'เปิดดูโปรไฟล์และ GitHub ก่อนตอบ',
    'chat.placeholder': 'ถามเรื่องทักษะ ผลงาน ประสบการณ์…',
    'chat.send': 'ส่ง',
    'chat.stop': 'หยุด',
    'chat.close': 'ปิดแชท',
    'chat.hello': 'สวัสดีครับ ถามเรื่องผลงาน ทักษะ ประสบการณ์ หรือช่องทางติดต่อได้เลยครับ',
    'chat.q1': 'ทักษะ ML ที่เก่งที่สุดคืออะไร',
    'chat.q2': 'เล่าโปรเจกต์ที่ดีที่สุดให้ฟังหน่อย',
    'chat.q3': 'งานล่าสุดทำอะไรบ้าง',
    'chat.q4': 'ทำไมควรจ้างเป็น AI engineer',
    'chat.error': 'เกิดข้อผิดพลาด ลองใหม่อีกครั้งนะครับ',
    'tool.get_profile': 'อ่านโปรไฟล์',
    'tool.list_github_repos': 'ดูรายชื่อ repo บน GitHub',
    'tool.get_repo_readme': 'อ่าน README',
    'tool.classify': 'หมวดคำถาม',
    'tool.search': 'ค้นข้อมูลโปรไฟล์',
    'lang.switch': 'English',
  },
}

const LangContext = createContext(null)

function initialLang() {
  try {
    const saved = localStorage.getItem('lang')
    if (saved === 'th' || saved === 'en') return saved
  } catch {
    /* storage blocked */
  }
  return navigator.language?.toLowerCase().startsWith('th') ? 'th' : 'en'
}

export function LangProvider({ children }) {
  const [lang, setLangState] = useState(initialLang)

  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])

  const setLang = useCallback((next) => {
    setLangState(next)
    try {
      localStorage.setItem('lang', next)
    } catch {
      /* storage blocked */
    }
  }, [])

  // section titles edited on /admin (profile.labels) win over the built-in strings
  const [labels, setLabels] = useState({})

  const value = useMemo(() => {
    const other = lang === 'th' ? 'en' : 'th'
    // same fallback rule as the backend's pick()
    const pick = (v) => (typeof v === 'string' ? v : (v?.[lang] || v?.[other] || ''))
    return {
      lang,
      setLang,
      setLabels,
      t: (key) => pick(labels[key]) || STRINGS[lang][key] || STRINGS[other][key] || key,
      pick,
    }
  }, [lang, setLang, labels])

  return <LangContext.Provider value={value}>{children}</LangContext.Provider>
}

// eslint-disable-next-line react/only-export-components
export const useLang = () => useContext(LangContext)
