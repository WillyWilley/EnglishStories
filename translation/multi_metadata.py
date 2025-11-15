#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
다국어 YouTube 메타데이터 생성기
- topic_info.yaml에서 각 언어별 제목 로드
- 언어별 템플릿 사용 (영어 템플릿 기반)
- 각 언어별 youtube_upload_{lang}.yaml 생성
"""

import json
import yaml
from pathlib import Path
from typing import Dict, List, Optional
import logging

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


# 언어별 템플릿 (영어 기준으로 번역됨)
LANGUAGE_TEMPLATES = {
    'ko': {
        'name': '한국어',
        'title_format': '🗣️ {topic}| 스토리를 통한 영어 학습📖',
        'description_template': ''' {topic}

매력적인 세계 이야기를 통해 실용적인 영어를 배워보세요! 듣기와 말하기 실력 향상에 완벽합니다.

📚 비디오 구조
이 비디오는 학습을 극대화하기 위해 세 부분으로 구성되어 있습니다:
1️⃣ 🎧 자막과 함께 듣기 — 자막을 보며 의미 추측하기
2️⃣ 🗣️ 따라하기 연습 — 각 문장을 따라하며 말하기 연습
3️⃣ 👂 자막 없이 듣기 — 이해도 테스트{timestamps}

🌟 이 비디오 활용법
1. 먼저 자막과 함께 보면서 이해하세요
2. 각 문장을 따라 말하는 연습을 하세요
3. 마지막으로 자막 없이 들어보세요
4. 자신감이 생길 때까지 이 과정을 반복하세요!

💪 매일 연습 팁
* 📅 이 비디오를 하루에 최소 한 번 시청하세요
* 🎤 섀도잉을 시도해보세요 (오디오와 함께 말하기)
* 🎙️ 자신의 목소리를 녹음하고 비교하세요
* 🎵 발음과 자연스러운 리듬에 집중하세요

📌 매일 영어 레슨을 받으려면 구독하세요!
✨ 새로운 회화 비디오가 정기적으로 업로드됩니다.

#영어공부
#영어회화
#영어연습
#일상영어
#ESL
#영어듣기
#영어말하기
#영어레슨
#영어학습
#세계이야기
{bgm_credits}''',
        'default_language': 'ko'
    },
    
    'ja': {
        'name': '日本語',
        'title_format': '🗣️ {topic}| 世界の物語で英語を学ぶ📖',
        'description_template': ''' {topic}

魅力的な世界の物語を通じて実用的な英語を学びましょう！リスニングとスピーキングのスキル向上に最適です。

📚 ビデオ構成
このビデオは学習を最大化するために3つのパートで構成されています:
1️⃣ 🎧 字幕と一緒に聞く — 字幕を見ながら意味を推測する
2️⃣ 🗣️ リピート練習 — 各文を繰り返してスピーキング練習
3️⃣ 👂 字幕なしで聞く — 理解度をテスト{timestamps}

🌟 このビデオの活用法
1. まず字幕と一緒に見て理解しましょう
2. 各文を繰り返す練習をしましょう
3. 最後に字幕なしで聞いてみましょう
4. 自信がつくまでこのプロセスを繰り返しましょう!

💪 毎日の練習のコツ
* 📅 このビデオを1日に最低1回視聴しましょう
* 🎤 シャドーイングを試しましょう（音声と一緒に話す）
* 🎙️ 自分の声を録音して比較しましょう
* 🎵 発音と自然なリズムに集中しましょう

📌 毎日の英語レッスンを受けるにはチャンネル登録！
✨ 新しい会話ビデオが定期的にアップロードされます。

#英語学習
#英語会話
#英語練習
#日常英語
#ESL
#英語リスニング
#英語スピーキング
#英語レッスン
#英語勉強
#世界の物語
{bgm_credits}''',
        'default_language': 'ja'
    },
    
    'zh': {
        'name': '简体中文',
        'title_format': '🗣️ {topic}| 通过世界故事学英语📖',
        'description_template': ''' {topic}

通过引人入胜的世界故事学习实用英语！非常适合提高听力和口语技能。

📚 视频结构
本视频包含三个部分以最大化学习效果:
1️⃣ 🎧 带字幕听 — 看字幕猜测意思
2️⃣ 🗣️ 跟读练习 — 跟读每个句子练习口语
3️⃣ 👂 无字幕听 — 测试理解能力{timestamps}

🌟 如何使用此视频
1. 首先带字幕观看以理解内容
2. 练习跟读每个句子
3. 最后尝试无字幕听
4. 重复此过程直到有信心!

💪 每日练习技巧
* 📅 每天至少观看此视频一次
* 🎤 尝试跟读（跟着音频说话）
* 🎙️ 录制自己的声音并比较
* 🎵 专注于发音和自然节奏

📌 订阅以获取每日英语课程！
✨ 定期上传新的会话视频。

#学英语
#英语会话
#英语练习
#日常英语
#ESL
#英语听力
#英语口语
#英语课程
#英语学习
#世界故事
{bgm_credits}''',
        'default_language': 'zh'
    },
    
    'es': {
        'name': 'Español',
        'title_format': '🗣️ {topic}| Aprende Inglés con Historias del Mundo📖',
        'description_template': ''' {topic}

¡Aprende inglés práctico a través de historias del mundo fascinantes! Perfecto para mejorar tus habilidades de escucha y habla.

📚 Estructura del Video
Este video contiene tres partes para maximizar tu aprendizaje:
1️⃣ 🎧 Escuchar con subtítulos — Adivina el significado con subtítulos
2️⃣ 🗣️ Práctica de repetición — Practica hablando repitiendo cada oración
3️⃣ 👂 Escuchar sin subtítulos — Prueba tu comprensión{timestamps}

🌟 Cómo Usar Este Video
1. Primero, mira con subtítulos para entender
2. Practica repitiendo cada oración
3. Finalmente, intenta escuchar sin subtítulos
4. ¡Repite este proceso hasta que te sientas seguro!

💪 Consejos de Práctica Diaria
* 📅 Mira este video al menos una vez al día
* 🎤 Intenta el shadowing (hablar junto con el audio)
* 🎙️ Grábate a ti mismo y compara
* 🎵 Concéntrate en la pronunciación y el ritmo natural

📌 ¡Suscríbete para recibir lecciones diarias de inglés!
✨ Nuevos videos de conversación subidos regularmente.

#AprenderInglés
#ConversaciónInglés
#PrácticaInglés
#InglésDiario
#ESL
#EscuchaInglés
#HablaInglés
#LeccionesInglés
#EstudiarInglés
#HistoriasMundo
{bgm_credits}''',
        'default_language': 'es'
    },
    
    'pt': {
        'name': 'Português',
        'title_format': '🗣️ {topic}| Aprenda Inglês com Histórias do Mundo📖',
        'description_template': ''' {topic}

Aprenda inglês prático através de histórias do mundo envolventes! Perfeito para melhorar suas habilidades de audição e fala.

📚 Estrutura do Vídeo
Este vídeo contém três partes para maximizar seu aprendizado:
1️⃣ 🎧 Ouvir com legendas — Adivinhe o significado com legendas
2️⃣ 🗣️ Prática de repetição — Pratique falando repetindo cada frase
3️⃣ 👂 Ouvir sem legendas — Teste sua compreensão{timestamps}

🌟 Como Usar Este Vídeo
1. Primeiro, assista com legendas para entender
2. Pratique repetindo cada frase
3. Finalmente, tente ouvir sem legendas
4. Repita este processo até se sentir confiante!

💪 Dicas de Prática Diária
* 📅 Assista este vídeo pelo menos uma vez por dia
* 🎤 Tente shadowing (falar junto com o áudio)
* 🎙️ Grave sua própria voz e compare
* 🎵 Concentre-se na pronúncia e ritmo natural

📌 Inscreva-se para aulas diárias de inglês!
✨ Novos vídeos de conversação enviados regularmente.

#AprenderInglês
#ConversaçãoInglês
#PráticaInglês
#InglêsDiário
#ESL
#AudiçãoInglês
#FalaInglês
#AulasInglês
#EstudarInglês
#HistóriasMundo
{bgm_credits}''',
        'default_language': 'pt'
    },
    
    'hi': {
        'name': 'हिन्दी',
        'title_format': '🗣️ {topic}| विश्व कहानियों से अंग्रेज़ी सीखें📖',
        'description_template': ''' {topic}

रोचक विश्व कहानियों के माध्यम से व्यावहारिक अंग्रेज़ी सीखें! सुनने और बोलने के कौशल सुधारने के लिए बिल्कुल सही।

📚 वीडियो संरचना
यह वीडियो आपकी सीखने को अधिकतम करने के लिए तीन भागों में है:
1️⃣ 🎧 उपशीर्षक के साथ सुनें — उपशीर्षक के साथ अर्थ का अनुमान लगाएं
2️⃣ 🗣️ दोहराने का अभ्यास — प्रत्येक वाक्य को दोहराकर बोलने का अभ्यास करें
3️⃣ 👂 उपशीर्षक के बिना सुनें — अपनी समझ का परीक्षण करें{timestamps}

🌟 इस वीडियो का उपयोग कैसे करें
1. पहले, समझने के लिए उपशीर्षक के साथ देखें
2. प्रत्येक वाक्य को दोहराने का अभ्यास करें
3. अंत में, उपशीर्षक के बिना सुनने का प्रयास करें
4. जब तक आत्मविश्वास महसूस न हो इस प्रक्रिया को दोहराएं!

💪 दैनिक अभ्यास सुझाव
* 📅 इस वीडियो को दिन में कम से कम एक बार देखें
* 🎤 शैडोइंग का प्रयास करें (ऑडियो के साथ बोलना)
* 🎙️ अपनी आवाज़ रिकॉर्ड करें और तुलना करें
* 🎵 उच्चारण और प्राकृतिक लय पर ध्यान दें

📌 दैनिक अंग्रेज़ी पाठों के लिए सदस्यता लें!
✨ नए संवाद वीडियो नियमित रूप से अपलोड किए जाते हैं।

#अंग्रेज़ीसीखें
#अंग्रेज़ीसंवाद
#अंग्रेज़ीअभ्यास
#दैनिकअंग्रेज़ी
#ESL
#अंग्रेज़ीसुनना
#अंग्रेज़ीबोलना
#अंग्रेज़ीपाठ
#अंग्रेज़ीअध्ययन
#विश्वकहानियां
{bgm_credits}''',
        'default_language': 'hi'
    },
    
    'vi': {
        'name': 'Tiếng Việt',
        'title_format': '🗣️ {topic}| Học Tiếng Anh qua Câu Chuyện Thế Giới📖',
        'description_template': ''' {topic}

Học tiếng Anh thực tế qua những câu chuyện thế giới hấp dẫn! Hoàn hảo để cải thiện kỹ năng nghe và nói.

📚 Cấu Trúc Video
Video này có ba phần để tối đa hóa việc học của bạn:
1️⃣ 🎧 Nghe với phụ đề — Đoán ý nghĩa với phụ đề
2️⃣ 🗣️ Luyện tập lặp lại — Luyện nói bằng cách lặp lại từng câu
3️⃣ 👂 Nghe không phụ đề — Kiểm tra khả năng hiểu{timestamps}

🌟 Cách Sử Dụng Video Này
1. Đầu tiên, xem với phụ đề để hiểu
2. Luyện tập lặp lại từng câu
3. Cuối cùng, thử nghe không phụ đề
4. Lặp lại quá trình này cho đến khi tự tin!

💪 Mẹo Luyện Tập Hàng Ngày
* 📅 Xem video này ít nhất một lần mỗi ngày
* 🎤 Thử shadowing (nói theo âm thanh)
* 🎙️ Ghi âm giọng mình và so sánh
* 🎵 Tập trung vào phát âm và nhịp điệu tự nhiên

📌 Đăng ký để nhận bài học tiếng Anh hàng ngày!
✨ Video hội thoại mới được đăng thường xuyên.

#HọcTiếngAnh
#HộiThoạiTiếngAnh
#LuyệnTiếngAnh
#TiếngAnhHàngNgày
#ESL
#NgheTiếngAnh
#NóiTiếngAnh
#BàiHọcTiếngAnh
#HọcTậpTiếngAnh
#CâuChuyệnThếGiới
{bgm_credits}''',
        'default_language': 'vi'
    },
    
    'id': {
        'name': 'Bahasa Indonesia',
        'title_format': '🗣️ {topic}| Belajar Bahasa Inggris dengan Cerita Dunia📖',
        'description_template': ''' {topic}

Pelajari bahasa Inggris praktis melalui cerita dunia yang menarik! Sempurna untuk meningkatkan kemampuan mendengar dan berbicara.

📚 Struktur Video
Video ini berisi tiga bagian untuk memaksimalkan pembelajaran Anda:
1️⃣ 🎧 Dengarkan dengan subtitle — Tebak makna dengan subtitle
2️⃣ 🗣️ Latihan pengulangan — Latih berbicara dengan mengulangi setiap kalimat
3️⃣ 👂 Dengarkan tanpa subtitle — Uji pemahaman Anda{timestamps}

🌟 Cara Menggunakan Video Ini
1. Pertama, tonton dengan subtitle untuk memahami
2. Latih mengulangi setiap kalimat
3. Akhirnya, coba dengarkan tanpa subtitle
4. Ulangi proses ini sampai Anda merasa percaya diri!

💪 Tips Latihan Harian
* 📅 Tonton video ini setidaknya sekali sehari
* 🎤 Coba shadowing (berbicara bersama audio)
* 🎙️ Rekam suara Anda sendiri dan bandingkan
* 🎵 Fokus pada pelafalan dan ritme alami

📌 Berlangganan untuk pelajaran bahasa Inggris harian!
✨ Video percakapan baru diunggah secara teratur.

#BelajarBahasaInggris
#PercakapanInggris
#LatihanInggris
#InggrisSehari
#ESL
#MendengarInggris
#BerbicaraInggris
#PelajaranInggris
#BelajarInggris
#CeritaDunia
{bgm_credits}''',
        'default_language': 'id'
    },
    
    'ar': {
        'name': 'العربية',
        'title_format': '🗣️ {topic}| تعلم الإنجليزية من قصص العالم📖',
        'description_template': ''' {topic}

تعلم الإنجليزية العملية من خلال قصص عالمية جذابة! مثالي لتحسين مهارات الاستماع والتحدث.

📚 هيكل الفيديو
يحتوي هذا الفيديو على ثلاثة أجزاء لتعظيم تعلمك:
1️⃣ 🎧 الاستماع مع الترجمة — تخمين المعنى مع الترجمة
2️⃣ 🗣️ ممارسة التكرار — تدرب على التحدث من خلال تكرار كل جملة
3️⃣ 👂 الاستماع بدون ترجمة — اختبر فهمك{timestamps}

🌟 كيفية استخدام هذا الفيديو
1. أولاً، شاهد مع الترجمة للفهم
2. تدرب على تكرار كل جملة
3. أخيراً، حاول الاستماع بدون ترجمة
4. كرر هذه العملية حتى تشعر بالثقة!

💪 نصائح الممارسة اليومية
* 📅 شاهد هذا الفيديو مرة واحدة على الأقل يومياً
* 🎤 جرب التظليل (التحدث مع الصوت)
* 🎙️ سجل صوتك وقارن
* 🎵 ركز على النطق والإيقاع الطبيعي

📌 اشترك للحصول على دروس إنجليزية يومية!
✨ يتم تحميل مقاطع فيديو محادثة جديدة بانتظام.

#تعلمالإنجليزية
#محادثةإنجليزية
#ممارسةالإنجليزية
#الإنجليزيةاليومية
#ESL
#استماعإنجليزي
#تحدثإنجليزي
#دروسإنجليزية
#دراسةالإنجليزية
#قصصالعالم
{bgm_credits}''',
        'default_language': 'ar'
    }
}


class MultilingualMetadataGenerator:
    """다국어 YouTube 메타데이터 생성기"""
    
    def __init__(self, session_path: Path):
        """
        초기화
        
        Args:
            session_path: 세션 디렉토리 경로
        """
        self.session_dir = Path(session_path)
        self.metadata_dir = self.session_dir / "youtube_metadata"
        self.metadata_dir.mkdir(exist_ok=True)
        
        # BGM 디렉토리 설정 (assets/bgm)
        self.bgm_dir = Path("assets") / "bgm"
        
        logger.info("\n" + "="*60)
        logger.info("Multilingual Metadata Generator")
        logger.info("="*60)
        logger.info(f"세션: {self.session_dir.name}")
        logger.info(f"출력: {self.metadata_dir}")
    
    def _load_topic_titles(self) -> Dict[str, str]:
        """
        topic_info.yaml에서 각 언어별 제목 로드
        
        Returns:
            각 언어별 제목 딕셔너리 (예: {'en': 'Title', 'ko': '제목', ...})
        """
        topic_file = self.session_dir / "topic_info.yaml"
        
        if not topic_file.exists():
            logger.error(f"topic_info.yaml 파일이 없습니다: {topic_file}")
            return {}
        
        try:
            with open(topic_file, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            
            # topic_info.yaml 구조: topic.titles.{lang}
            if 'topic' in data and 'titles' in data['topic']:
                titles = data['topic']['titles']
                logger.info(f"✅ 제목 로드 완료: {len(titles)}개 언어")
                return titles
            else:
                logger.error("topic_info.yaml에 'topic.titles' 항목이 없습니다")
                return {}
                
        except Exception as e:
            logger.error(f"topic_info.yaml 로드 실패: {e}")
            return {}
    
    def _load_bgm_credits(self) -> List[Dict]:
        """assets/bgm 폴더에서 BGM 1, 2, 3, 4 정보 로드 (license.txt에서)"""
        bgm_list = []
        
        # BGM 1, 2, 3, 4 순서로 로드
        for bgm_num in [1, 2, 3, 4]:
            bgm_folder = self.bgm_dir / str(bgm_num)
            license_file = bgm_folder / f"license{bgm_num}.txt"
            
            if license_file.exists():
                try:
                    with open(license_file, 'r', encoding='utf-8') as f:
                        license_text = f.read().strip()
                        
                        # license.txt를 그대로 BGM 크레딧으로 사용
                        bgm_list.append({
                            'number': bgm_num,
                            'license_text': license_text
                        })
                        logger.info(f"✅ Loaded BGM {bgm_num} license")
                except Exception as e:
                    logger.warning(f"Failed to load BGM {bgm_num} license: {e}")
            else:
                logger.warning(f"BGM {bgm_num} license file not found: {license_file}")
        
        if bgm_list:
            logger.info(f"📀 Total BGM loaded: {len(bgm_list)}")
        else:
            logger.warning("⚠️ No BGM license files found in assets/bgm")
        
        return bgm_list
    
    def _format_bgm_credits(self, bgm_list: List[Dict]) -> str:
        """BGM 크레딧 포맷팅"""
        if not bgm_list:
            return ""
        
        lines = ["\n\n🎵 Background Music Credits"]
        lines.append("-" * 30)
        
        for bgm in bgm_list:
            license_text = bgm.get('license_text', '')
            if license_text:
                lines.append(license_text)
                if len(bgm_list) > 1:
                    lines.append("")
        
        return '\n'.join(lines)
    
    def _seconds_to_timestamp(self, seconds: float) -> str:
        """초를 MM:SS 형식으로 변환"""
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes:02d}:{secs:02d}"
    
    def _load_timestamps(self) -> str:
        """타임스탬프 정보 로드"""
        timestamp_file = self.session_dir / "timestamps.json"
        
        if not timestamp_file.exists():
            return ""
        
        try:
            with open(timestamp_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            timestamps = data.get('timestamps', [])
            if not timestamps:
                return ""
            
            lines = ["\n\n⏱️ Timeline"]
            lines.append("-" * 30)
            
            for item in timestamps:
                time_str = self._seconds_to_timestamp(item['start_time'])
                label = item.get('label', 'Section')
                lines.append(f"{time_str} {label}")
            
            return '\n'.join(lines)
            
        except Exception as e:
            logger.error(f"타임스탬프 로드 실패: {e}")
            return ""
    
    def generate_metadata_for_language(self, lang_code: str, topic_title: str) -> bool:
        """특정 언어의 메타데이터 생성"""
        if lang_code not in LANGUAGE_TEMPLATES:
            logger.error(f"지원하지 않는 언어: {lang_code}")
            return False
        
        template = LANGUAGE_TEMPLATES[lang_code]
        lang_name = template['name']
        
        logger.info(f"\n{'─'*60}")
        logger.info(f"생성 중: {lang_name} ({lang_code})")
        logger.info(f"{'─'*60}")
        
        # 제목 생성
        title = template['title_format'].format(topic=topic_title)
        
        # 타임스탬프 로드
        timestamps = self._load_timestamps()
        
        # BGM 크레딧 로드
        bgm_list = self._load_bgm_credits()
        bgm_credits = self._format_bgm_credits(bgm_list)
        
        # 설명 생성
        description = template['description_template'].format(
            topic=topic_title,
            timestamps=timestamps,
            bgm_credits=bgm_credits
        )
        
        # YAML 데이터 생성
        youtube_data = {
            'title': title,
            'description': description,
            'category_id': 27,
            'privacy_status': 'public',
            'default_language': template['default_language'],
            'video_file': str(self.session_dir / 'video' / 'final.mp4')
        }
        
        # 썸네일 추가
        thumbnail_path = self.session_dir / 'thumbnail.jpg'
        if thumbnail_path.exists():
            youtube_data['thumbnail_file'] = str(thumbnail_path)
        
        # 자막 파일 추가
        subtitle_path = self.session_dir / 'subtitles' / f'final_{lang_code}.srt'
        if subtitle_path.exists():
            youtube_data['subtitle_file'] = str(subtitle_path)
            logger.info(f"  ✅ 자막: {subtitle_path.name}")
        
        # YAML 파일 저장
        output_file = self.metadata_dir / f"youtube_upload_{lang_code}.yaml"
        with open(output_file, 'w', encoding='utf-8') as f:
            yaml.dump(youtube_data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        
        logger.info(f"  ✅ 생성 완료: {output_file.name}")
        logger.info(f"  제목: {title[:50]}...")
        
        return True
    
    def generate_all(self, languages: List[str] = None) -> Dict[str, bool]:
        """모든 언어 메타데이터 생성"""
        # 제목 로드
        titles = self._load_topic_titles()
        
        if not titles:
            logger.error("제목을 로드할 수 없습니다")
            return {}
        
        # 생성할 언어 결정
        if languages is None:
            languages = list(LANGUAGE_TEMPLATES.keys())
        
        # 제목이 있는 언어만 생성
        available_languages = [lang for lang in languages if lang in titles]
        
        if not available_languages:
            logger.error("생성 가능한 언어가 없습니다")
            return {}
        
        logger.info(f"\n생성 대상 언어: {', '.join(available_languages)}")
        
        # 각 언어별 생성
        results = {}
        for lang in available_languages:
            topic_title = titles[lang]
            success = self.generate_metadata_for_language(lang, topic_title)
            results[lang] = success
        
        # 최종 요약
        logger.info(f"\n{'='*60}")
        logger.info(f"생성 완료!")
        logger.info(f"{'='*60}")
        logger.info(f"출력 폴더: {self.metadata_dir}")
        logger.info(f"\n생성된 파일:")
        
        for lang, success in results.items():
            if success:
                lang_name = LANGUAGE_TEMPLATES[lang]['name']
                output_file = self.metadata_dir / f"youtube_upload_{lang}.yaml"
                size = output_file.stat().st_size / 1024 if output_file.exists() else 0
                logger.info(f"  ✅ youtube_upload_{lang}.yaml ({lang_name}, {size:.1f} KB)")
        
        success_count = sum(results.values())
        logger.info(f"\n성공: {success_count}/{len(results)}")
        
        return results


def find_latest_project():
    """data 폴더에서 가장 최근 프로젝트 찾기"""
    data_dir = Path("data")
    
    if not data_dir.exists():
        return None
    
    # topic_info.yaml과 final.mp4가 있는 프로젝트만
    projects = []
    for folder in data_dir.iterdir():
        if folder.is_dir():
            topic_file = folder / "topic_info.yaml"
            video_file = folder / "video" / "final.mp4"
            if topic_file.exists() and video_file.exists():
                projects.append(folder)
    
    if not projects:
        return None
    
    # 가장 최근 수정된 프로젝트
    projects.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return projects[0]


def select_project_interactive():
    """대화형 프로젝트 선택"""
    data_dir = Path("data")
    
    if not data_dir.exists():
        print("❌ data 폴더가 없습니다")
        return None
    
    # 유효한 프로젝트 찾기
    projects = []
    for folder in data_dir.iterdir():
        if folder.is_dir():
            topic_file = folder / "topic_info.yaml"
            video_file = folder / "video" / "final.mp4"
            if topic_file.exists() and video_file.exists():
                projects.append(folder)
    
    if not projects:
        print("❌ 유효한 프로젝트가 없습니다 (topic_info.yaml과 final.mp4 필요)")
        return None
    
    if len(projects) == 1:
        print(f"✅ 프로젝트 자동 선택: {projects[0].name}")
        return projects[0]
    
    # 여러 프로젝트가 있으면 선택
    print("\n📁 사용 가능한 프로젝트:")
    for i, proj in enumerate(projects, 1):
        print(f"  {i}. {proj.name}")
    
    while True:
        try:
            choice = input(f"\n프로젝트 선택 (1-{len(projects)}): ").strip()
            idx = int(choice) - 1
            if 0 <= idx < len(projects):
                return projects[idx]
            else:
                print("잘못된 번호입니다")
        except (ValueError, KeyboardInterrupt):
            return None


def main():
    """메인 실행 함수"""
    import sys
    
    # session_path 결정
    if len(sys.argv) >= 2:
        # 커맨드라인 인자로 지정
        session_path = Path(sys.argv[1])
    else:
        # 대화형 선택
        session_path = select_project_interactive()
        if not session_path:
            print("\n프로젝트가 선택되지 않았습니다")
            sys.exit(0)
    
    # 특정 언어 지정 여부
    if len(sys.argv) > 2:
        languages = [lang.strip() for lang in sys.argv[2].split(',')]
        # 유효성 검사
        for lang in languages:
            if lang not in LANGUAGE_TEMPLATES:
                logger.error(f"지원하지 않는 언어: {lang}")
                sys.exit(1)
    else:
        # 모든 언어 자동 생성
        languages = None
        logger.info(f"\n💡 모든 언어로 자동 생성합니다")
    
    try:
        generator = MultilingualMetadataGenerator(session_path)
        results = generator.generate_all(languages)
        
        # 결과 확인
        if all(results.values()):
            print("\n✅ 모든 메타데이터 생성 완료!")
            sys.exit(0)
        else:
            print("\n⚠️  일부 메타데이터 생성 실패")
            sys.exit(1)
    
    except Exception as e:
        print(f"\n❌ 오류: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()