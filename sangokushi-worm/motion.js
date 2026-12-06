// 지렁이 머리 이동 규칙. 서버 판정과 클라이언트 예측이 같은 함수를 써야 예측이 어긋나지 않는다.
// dt 1 = 1/60초. 서버는 입력 하나당 3프레임(20Hz 틱 한 번)을 진행한다.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.Motion = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  const SPEED = 2.7, BOOST = 5.4, FRAMES_PER_TICK = 3, MIN_BOOST_TROOPS = 5;

  // 선회 속도: 군주와 휘하 장수 지력 평균이 높을수록 빠르다
  const turnRate = avgIntel => 0.05 + avgIntel / 2500;

  // st = {x, y, a}. tgt 방향으로 rate만큼 꺾은 뒤 앞으로 나아간다. st를 직접 바꾼다.
  function advance(st, tgt, boosting, rate, dt = 1) {
    let d = tgt - st.a;
    d = Math.atan2(Math.sin(d), Math.cos(d));
    const turn = rate * dt;
    st.a += Math.max(-turn, Math.min(turn, d));
    const sp = (boosting ? BOOST : SPEED) * dt;
    st.x += Math.cos(st.a) * sp;
    st.y += Math.sin(st.a) * sp;
    return st;
  }

  return { advance, turnRate, SPEED, BOOST, FRAMES_PER_TICK, MIN_BOOST_TROOPS };
});
