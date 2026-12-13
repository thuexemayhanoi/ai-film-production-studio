# Hợp đồng engine CP05 (three.js r170, ES module, chạy headless SwiftShader)
Chung: chỉ `import * as THREE from 'three'` và `three/addons/...`. Tất định: không Math.random (dùng hàm `rand(seed)` tự viết),
không Date.now/performance.now, không tải file/ảnh/font ngoài (texture vẽ bằng CanvasTexture/DataTexture được phép).
Đơn vị mét, trục Y hướng lên. `window.R` là WebGLRenderer (ACESFilmic, sRGB, shadowMap PCFSoft) — đừng tạo renderer.
Ngân sách: cả cảnh ≤ 400k tam giác, renderFrame ≤ 0,6 s/khung 1080p trên CPU.

## people.js
```js
export function makePerson(kind, opts)   // kind: 'fisherman'|'wife'|'servant'|'guard'; opts: {state:'poor'|'rich'|'noble'|'queen', seed:number}
// trả về {
//   root: THREE.Group,          // chân chạm y=0, mặt nhìn +Z; ông lão cao ≈1,62 m, bà lão ≈1,52 m
//   pose(name, t),              // name: stand|walk|sit|kneel|pull_net|bow|point|yell|throne|none; t giây cho chu kỳ (thở, bước, kéo lưới)
//   talk(open),                 // độ mở miệng 0..1
//   look(yaw, pitch),           // quay đầu (radian)
//   headWorld()                 // THREE.Vector3 tâm đầu trong toạ độ thế giới
// }
export function makeFish()       // {root, update(t), glow(k)}  dài ≈0,35 m, đầu hướng +X, vây/đuôi uốn theo t, glow 0..1
```
YÊU CẦU ĐẸP (quan trọng nhất): nhân vật stylized kiểu phim hoạt hình 3D người lớn, tỷ lệ thật (đầu ≈ 1/7,5 chiều cao),
khối mềm bo tròn (CapsuleGeometry, LatheGeometry, SphereGeometry đã nắn bằng biến dạng đỉnh), có cổ, vai, bàn tay có ngón gộp.
Mặt: hộp sọ thuôn, gò má, cằm, mũi rõ sống, hốc mắt lõm, mắt nhỏ có mí trên + tròng đen có điểm sáng, lông mày, tai, môi có thể mở.
Ông lão: da nâu rám nắng có nếp nhăn trán (bump nhẹ), râu và tóc bạc nhiều lớp, nón lá hình nón có vành; áo bà ba bạc màu, quần xắn.
Bà lão: da sáng hơn, tóc búi sau gáy, mặt sắc, khóe miệng trễ; trang phục theo state: poor áo nâu vá; rich áo lụa chàm;
noble áo gấm đỏ thẫm, trâm vàng; queen áo long phượng đỏ-vàng, khăn vấn + mũ miện vàng. Vải là khối có nếp (biến dạng đỉnh), không phải hộp.
Vật liệu MeshStandardMaterial/MeshPhysicalMaterial (sheen cho vải, roughness da 0,55), không màu phẳng chói. Servant/guard: cùng khung người, áo đồng phục, guard cầm giáo.
Cá vàng: thân thon cong, vảy ánh kim (MeshPhysicalMaterial metalness 0,6 + iridescence), mắt to có hồn, vây lưng/vây đuôi mỏng bán trong suốt.

## sets.js
```js
export function buildSet(scene, shot)
// shot có: set (hut|house|mansion|palace|shore|sea), time (dawn|day|dusk|night), sea_mood 0..5, wife_state, actors[]
// trả về {
//   anchors: { fisherman:{pos:[x,y,z], rotY}, wife:{pos,rotY}, fish:{pos,rotY}, focus:[x,y,z],
//              extras:[{kind:'servant'|'guard', pos:[x,y,z], rotY}] },   // vị trí đặt diễn viên hợp lý cho bối cảnh
//   update(t)                    // sóng, mây, mưa, chớp, lửa đèn lồng... theo t
// }
```
Tự dựng: bầu trời (gradient + mây), sương mù, ánh sáng (key ấm + rim lạnh + đèn lồng/đuốc khi dusk/night), bóng đổ 1 đèn,
biển Gerstner (biên độ và màu theo sea_mood: 0 xanh ngọc phẳng, 1 gợn, 2 bạc đầu, 3 vẩn đục xám nâu, 4 đen như dầu mây chì, 5 bão đen + mưa xiên + chớp),
bờ cát, đá. hut: chòi tranh xiêu, cửa, bậc, máng lợn gỗ nứt. house: nhà ngói ba gian, sân gạch đỏ, máng mới.
mansion: dinh thự mái cong ngói, cột son, đèn lồng đỏ, sân đá. palace: điện lớn mái đao, cột rồng son, thảm đỏ, ngai vàng trên bậc, cờ phướn.
sea: thuyền nan giữa biển (fisherman đứng/quỳ trên thuyền, anchors.fisherman.pos trên sàn thuyền).
QUY TẮC CHỖ TRỐNG: trong vòng 6 m phía trước mặt mỗi diễn viên (theo rotY) và cao 0–3 m không có cột/tường/đồ vật nào để camera đứng.
Cảnh night/bão vẫn phải đọc được hình: nhân vật có rim light + đèn lồng/đuốc/chớp, exposure đủ, không đen kịt. Đặt window.R.toneMappingExposure 0,85–1,1 cho hợp cảnh, không cháy sáng.

## camera.js
```js
export function makeCamera(shot, info)   // info: {focus: Vector3, subject: Vector3 (luôn có), subjectYaw: số (hướng mặt chủ thể, mặt nhìn theo (sin y, 0, cos y)), over: Vector3|null (đầu nhân vật kia, cho ots)}
// trả về { camera: THREE.PerspectiveCamera (aspect 16/9), update(t) }
```
shot.camera.type: wide|medium|close|ots|drone|push_in|pull_out|orbit; chuyển động chậm, ease in-out suốt shot.dur.
Camera LUÔN nằm ở nửa không gian phía trước mặt chủ thể (lệch 15–60°), nhìn vào subject; ots: đặt sau vai `over`, nhìn qua vai vào subject.
Trong nhà (hut/house/mansion/palace): khoảng cách camera–subject 2–5 m, cao 1,3–2,2 m, KHÔNG xuyên vật thể. near=0,05.
Đặt đầu chủ thể ở 1/3 trên khung, không để mặt rơi vào 18% đáy (chỗ phụ đề), chân trời theo 1/3. close: ống kính 50–70 mm, mặt chiếm ~1/3 cao khung.
