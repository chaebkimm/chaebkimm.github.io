세종과학펠로우십 연구계획서 예비실험 재현 방법

Python 3.9 이상, 표준 라이브러리만 사용한다. ZIP을 풀고 다음 명령을 실행한다.

1. 계획서 표 1 재현
   python3 "QSharp branch certificate pilot.py" > rerun.json
   python3 -c "from pathlib import Path; assert Path('rerun.json').read_bytes() == Path('QSharp branch certificate results.json').read_bytes(); print('MATCH')"
   python3 "패리티_판독회로_설계비교.py"

   기준 사례, 서로 다른 결함 5건, 공급 일정 2건을 순서대로 출력한다.
   기준 결과 JSON의 SHA-256은 0a2a03589f9843195070fa4090d3009ff170212dffc7aaf53668c8bd28c0f3f3이다.
   분기 연결 교환                FEEDFORWARD_MISMATCH
   공급 전 매직 스테이트 소비    FACTORY_BUFFER_UNDERFLOW
   논리 큐비트 상한 1개 신고     ALLOCATION_BOUND
   분기별 합성 허용치 1/400 신고 ACCURACY_BOUND
   합류 대기 생략                JOIN_INVARIANT_VIOLATION
   공급이 시각 2에 도달하면 시각 4, 시각 5에 도달하면 대기 후 시각 7에 합류한다.

2. 세 입력 파일로 실행
   python3 "QSharp branch certificate pilot.py" --program example/program.json --witness example/witness.json --contract example/contract.json

   program.json은 동시에 살아 있는 논리 큐비트, 측정할 큐비트, 회전할 데이터 큐비트와
   두 측정값에 대응하는 회전을 정의한다. 회전각은 kπ/4 + r 라디안이다. 정수 k와
   유리수 r을 각각 pi_over_four_units와 offset_radians에 기록한다.
   witness.json은 각 경로의 실행 게이트, 피연산자, 시작 시각, 대기 주기와 합류 시의
   배치를 담는다. 신고할 최대 큐비트 수, 모든 분기의 오차 상한, 합류 시각을 함께 적는다.
   contract.json은 측정값을 쓸 수 있는 시각, 초기 배치, 매직 스테이트 공급 시각·수량,
   버퍼 용량 및 장치가 지원하는 게이트별 소요 시간·토큰 수를 제공한다. 시간은 정수 주기다. 기본 예제의 공통 준비는 d와 0 상태의 a에 H를 적용하는 것이며,
   a를 측정해 얻은 값을 공개하고 합류 뒤 a를 초기화한다.
   거부되면 결과 코드를 출력하고 종료 상태 1을 반환한다. 잘못된 입력 형식은 종료 상태 2다.

3. 다른 프로그램과 장치로 검사
   python3 "QSharp branch certificate pilot.py" --program variant/program.json --witness variant/witness.json --contract variant/contract.json
   python3 "QSharp branch certificate pilot.py" --program variant/program.json --witness variant/witness.json --contract variant/contract.json --arrival 10

   세 큐비트(x, meter, spare)를 할당하고, 측정값 0이면 x에 T†, 1이면 S를 실행한다.
   두 게이트의 소요 시간은 각각 2주기다. 첫 명령은 공급 시각 6에 1토큰을 쓰며
   정상 합류 시각은 11이다. 첫 명령의 각도 잔차는 -1/50 라디안이다. 두 명령의
   오차 상한 1/100은 통과한다. 공급이 10에 도달하면 두 경로가 15에 합류한다.
   variant/witness.json을 복사해 width_bound를 2로 바꾸면 ALLOCATION_BOUND,
   branch_error_bound를 "1/200"으로 바꾸면 ACCURACY_BOUND가 나온다.

4. 판정의 범위
   이 소형 모형은 한 보조 큐비트의 이진 측정, 두 경로 각각의 Z축 회전 한 개, 고정 배치와
   한 번의 공급을 다룬다. 장치가 제공하는 I, T, T†, S, Z의 이상적 게이트 의미와
   측정·보정·보조 비트 초기화에 공통으로 쓰이는 준비 및 종료 절차를 전제로 한다.
   큐비트는 분기 구간 전체에 살아 있다. 게이트 수행 시간과 토큰 수는 장치 입력에서 읽는다.
   매직 스테이트 버퍼는 비어 있는 상태에서 시작하고 공급과 소비가 겹치면 먼저 공급한다.
   용량을 넘는 공급은 버린다. 다시 실행할 때는 두 경로에서 모두 게이트 도중이 아닌 공급
   경계에서 일시 정지할 수 있는지 확인한다. 이미 끝난 게이트에는 대기 시간을 더하고
   시작 전 게이트는 뒤로 민다. 대기 중 물리 메모리 오류는 모델 범위 밖이다.
   중첩 분기·회로 전체의 일반 동등성·Q# 번역은 검사 범위 밖이며, 루프 접기 및
   패치 재배치에 따른 시간 가설은 본 과제에서 따로 시험한다.

   두 경로는 측정 뒤 고전적으로 선택되므로 전역 위상까지 같은 기준 회전을 허용한다.
   지원하는 게이트와 kπ/4가 일치하면 해당 분기의 반 다이아몬드 거리는 |r|/2 이하이다.
   기본 예제의 m=1에서는 정확한 값이 sin(0.005) ≈ 0.0049999792이고, 따라서 1/200
   이하다. m=0의 오차는 0이다. 두 측정값이 같은 확률로 나오는 기본 예제 전체에서는
   공개 측정값을 포함한 채널 오차가 sin(0.005)/2 ≈ 0.0024999896으로 1/400보다 작다.
   검사기는 분기 확률을 사용하지 않고 각 경로에 같은 상한을 요구하므로, m=1 분기에
   대해 신고한 1/400을 거부한다.

5. 패리티 판독 실험
   두 데이터 큐비트의 16개 행렬 단위를 모두 대조한다. 보조 큐비트 판독과 제자리
   판독은 공개 비트와 남은 데이터 상태가 16/16 일치한다. 개별 측정 후 XOR에서는
   비트가 16/16, 전체 출력은 12/16 일치한다. 상태 차이가 있는 행렬 단위는
   |00><11|, |11><00|, |01><10|, |10><01|이다.
