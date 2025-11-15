"""
이미지 프로세서 - 원본 확인만 하는 버전
이미지를 처리하지 않고 원본 이미지 존재 여부만 확인
동적 scene 개수 지원
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

class ImageProcessor:
    """이미지 확인 클래스 - 처리하지 않음"""
    
    STANDARD_RESOLUTION = (1920, 1080)  # Full HD
    
    def __init__(self, images_dir, session_path):
        self.images_dir = Path(images_dir)
        self.session_path = Path(session_path)
        
        # script.json에서 scene 개수 읽기
        self.scene_count = self._get_scene_count()
        
        print(f"✅ ImageProcessor 초기화 완료")
        print(f"   이미지 디렉토리: {self.images_dir}")
        print(f"   Scene 개수: {self.scene_count}개")
        print(f"   📌 원본 이미지 확인 모드 (처리 없음)")
    
    def _get_scene_count(self):
        """script.json에서 scene 개수 확인"""
        try:
            script_path = self.session_path / 'script.json'
            if script_path.exists():
                import json
                with open(script_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return len(data.get('scenes', []))
        except Exception as e:
            print(f"  ⚠️ script.json 읽기 실패: {e}")
        return 5  # 기본값
    
    def process_all_images(self):
        """이미지 확인만 수행 (처리하지 않음)"""
        print(f"\n🖼️ 원본 이미지 확인 중... (총 {self.scene_count}개 scene)")
        print("   ⚠️ 이미지 처리를 건너뜁니다 (원본 사용)")
        
        results = {
            'processed': [],  # 실제로는 처리하지 않지만 호환성을 위해 유지
            'failed': [],
            'stats': {}
        }
        
        # 이미지 확인 (scene_01.png ~ scene_N.png) - 동적으로
        for i in range(1, self.scene_count + 1):
            found = False
            
            # scene_01.png 형식 확인
            source_path = self.images_dir / f"scene_{i:02d}.png"
            if source_path.exists():
                print(f"  ✅ Scene {i}: {source_path.name} (원본 발견)")
                results['processed'].append({
                    'scene': i,
                    'source': str(source_path),
                    'target': str(source_path),  # 원본을 그대로 사용
                    'size': self._get_image_size(source_path),
                    'status': 'original'
                })
                found = True
            
            # scene_0X.png 형식 확인
            if not found:
                source_path = self.images_dir / f"scene_0{i}.png"
                if source_path.exists():
                    print(f"  ✅ Scene {i}: {source_path.name} (원본 발견)")
                    results['processed'].append({
                        'scene': i,
                        'source': str(source_path),
                        'target': str(source_path),  # 원본을 그대로 사용
                        'size': self._get_image_size(source_path),
                        'status': 'original'
                    })
                    found = True
            
            # scene_X.png 형식 확인 (0 없이)
            if not found:
                source_path = self.images_dir / f"scene_{i}.png"
                if source_path.exists():
                    print(f"  ✅ Scene {i}: {source_path.name} (원본 발견)")
                    results['processed'].append({
                        'scene': i,
                        'source': str(source_path),
                        'target': str(source_path),  # 원본을 그대로 사용
                        'size': self._get_image_size(source_path),
                        'status': 'original'
                    })
                    found = True
            
            if not found:
                # 원본이 없으면 테스트 이미지 생성
                print(f"  ⚠️ Scene {i}: 원본 이미지 없음 - 테스트 이미지 생성")
                test_img = self._create_test_image(i)
                if test_img:
                    results['processed'].append({
                        'scene': i,
                        'source': 'generated',
                        'target': str(test_img),
                        'size': (1920, 1080),
                        'status': 'test'
                    })
                else:
                    results['failed'].append(f"scene_{i:02d}")
                    print(f"  ❌ Scene {i}: 이미지 생성 실패")
        
        # 통계
        original_count = sum(1 for r in results['processed'] if r.get('status') == 'original')
        test_count = sum(1 for r in results['processed'] if r.get('status') == 'test')
        
        results['stats'] = {
            'total_processed': len(results['processed']),
            'total_failed': len(results['failed']),
            'original_images': original_count,
            'test_images': test_count,
            'resolution': 'original'  # 원본 해상도 유지
        }
        
        print(f"\n📊 이미지 확인 완료:")
        print(f"  원본 이미지: {original_count}개")
        print(f"  테스트 이미지: {test_count}개")
        print(f"  실패: {len(results['failed'])}개")
        print(f"\n💡 참고: 이미지 처리를 건너뛰고 원본을 그대로 사용합니다")
        
        return results
    
    def _get_image_size(self, image_path):
        """이미지 크기 확인 (열지 않고 빠르게)"""
        try:
            with Image.open(image_path) as img:
                return img.size
        except:
            return (0, 0)
    
    def _create_test_image(self, scene_num):
        """테스트용 이미지 생성 (원본이 없을 때만)"""
        try:
            # test 이미지는 원본과 구분되도록 다른 이름 사용
            test_img_path = self.images_dir / f"test_scene_{scene_num:02d}.png"
            
            # 이미 존재하면 재사용
            if test_img_path.exists():
                return test_img_path
            
            # 단색 이미지 생성 (어두운 색상 사용)
            # 더 많은 색상 패턴 생성
            base_colors = [
                (50, 50, 50),    # 진한 회색
                (40, 40, 40),    # 더 진한 회색
                (30, 30, 30),    # 거의 검정
                (60, 60, 60),    # 중간 회색
                (45, 45, 45),    # 진한 회색
                (55, 55, 55),    # 중회색
                (35, 35, 35),    # 진회색
                (65, 65, 65),    # 밝은 회색
                (42, 42, 42),    # 진한 회색
                (52, 52, 52)     # 중간 회색
            ]
            
            # scene 번호에 맞춰 색상 선택 (반복 가능)
            color = base_colors[(scene_num - 1) % len(base_colors)]
            
            img = Image.new('RGB', self.STANDARD_RESOLUTION, color)
            
            # 장면 번호 추가
            draw = ImageDraw.Draw(img)
            try:
                font = ImageFont.truetype("arial.ttf", 80)
            except:
                font = ImageFont.load_default()
            
            text = f"Test Scene {scene_num}\n(Original Missing)"
            
            # 텍스트 위치 계산
            lines = text.split('\n')
            y_offset = 0
            for line in lines:
                bbox = draw.textbbox((0, 0), line, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                
                x = (img.width - text_width) // 2
                y = (img.height // 2) - 50 + y_offset
                
                draw.text((x, y), line, fill=(200, 200, 200), font=font)
                y_offset += text_height + 10
            
            img.save(test_img_path, 'PNG')
            print(f"      📝 테스트 이미지 생성: {test_img_path.name}")
            return test_img_path
            
        except Exception as e:
            print(f"      ❌ 테스트 이미지 생성 실패: {e}")
            return None
    
    def cleanup_processed_images(self):
        """기존 처리된 이미지 정리 (선택사항)"""
        print("\n🗑️ 기존 처리된 이미지 정리 중...")
        
        cleaned = 0
        patterns = [
            "*_processed.png",
            "*_processed.jpg",
            "scene_*_test.png"  # 이전 버전의 테스트 이미지
        ]
        
        for pattern in patterns:
            for file in self.images_dir.glob(pattern):
                try:
                    file.unlink()
                    cleaned += 1
                    print(f"  삭제: {file.name}")
                except Exception as e:
                    print(f"  ⚠️ 삭제 실패 ({file.name}): {e}")
        
        if cleaned > 0:
            print(f"  ✅ {cleaned}개 파일 정리 완료")
        else:
            print(f"  ℹ️ 정리할 파일 없음")
        
        return cleaned