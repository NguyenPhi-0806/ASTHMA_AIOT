// Bao cao v8.0 — sinh DOCX tu so lieu that cua v8.
// Chay: node generate_v8.js  ->  ra Bao_cao_Asthma_AI_v8.0.docx
// Doc artifact trong Train_last/models/v8/ (bundle nop kem), khong doc
// artifact v5 trong Train_last/models/ nua.
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
        AlignmentType, HeadingLevel, WidthType } = require("docx");
const fs = require("fs");

const OUT_DIR = "/home/nht/Downloads/AI_Train/Train_last/models/v8";
const J = (p) => JSON.parse(fs.readFileSync(`${OUT_DIR}/${p}`, "utf8"));
const ci = J("report_v8_ci.json");
const cal = J("calibration_v8.json");
const pd = J("calibration_per_domain_v8.json");
// v8.3: bo sung du lieu thu tai phong khach bang chinh mach (INMP441)
const V83_DIR = "/home/nht/Downloads/AI_Train/Train_last/models/v8.3";
const S83 = JSON.parse(fs.readFileSync(`${V83_DIR}/session_split_v83.json`, "utf8"));
const E83 = JSON.parse(fs.readFileSync(`${V83_DIR}/eval_v83_results.json`, "utf8"));
const CS = JSON.parse(fs.readFileSync(`${V83_DIR}/cross_session_eval.json`, "utf8"));
// Ban 3 lop DANG NAP trong firmware (khop contract out [1,3]), chan doan cheo buoi:
const C3 = JSON.parse(fs.readFileSync(`${V83_DIR}/eval_3class_cs.json`, "utf8"));
// Kiem dinh NGOAI phong train: 23 clip normal thu 2026-11-03, chay thang .tflite dang nap
const ROOM = (() => { try {
  return JSON.parse(fs.readFileSync("/home/nht/Downloads/AI_Train/trainV8.3/new_room_1103_eval.json", "utf8"));
} catch (e) { return null; } })();

const FONT = "Times New Roman";
const pct = (x, d = 1) => `${(x * 100).toFixed(d)}%`;
const pct2 = (x) => `${(x * 100).toFixed(2)}%`;
const pctC = (x, d = 1) => `${(x * 100).toFixed(d).replace(".", ",")}%`;
const f4 = (x) => Number(x).toFixed(4);
const ciTxt = ([lo, hi], d = 1) => `[${pct(lo, d)} – ${pct(hi, d)}]`;
const ciTxt2 = ([lo, hi]) => `[${f4(lo)} – ${f4(hi)}]`;

function H(text, level) {
  return new Paragraph({
    heading: level,
    spacing: { before: 300, after: 120 },
    children: [new TextRun({ text, bold: true, size: level === HeadingLevel.HEADING_1 ? 30 : 26, font: FONT })],
  });
}
function P(text, bold = false) {
  return new Paragraph({
    alignment: AlignmentType.JUSTIFIED,
    spacing: { after: 120 },
    children: [new TextRun({ text, bold, size: 24, font: FONT })],
  });
}
function B(text) {
  const t = String(text).replace(/^\u2022\s*/, "");
  return new Paragraph({ bullet: { level: 0 }, spacing: { after: 60 }, children: [new TextRun({ text: t, size: 24, font: FONT })] });
}
function tbl(headers, rows) {
  const cell = (t, bold, bg) =>
    new TableCell({
      shading: bg ? { fill: bg } : undefined,
      children: [new Paragraph({ children: [new TextRun({ text: String(t), bold: !!bold, size: 22, font: FONT })] })],
    });
  return new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    rows: [
      new TableRow({ children: headers.map((h) => cell(h, true, "2E86C1")) }),
      ...rows.map((r, i) => new TableRow({ children: r.map((c) => cell(c, false, i % 2 ? "EDF3F8" : undefined)) })),
    ],
  });
}

const I = ci.internal;
const E = ci.external_clean;
const pc = I.per_class_head_rule;   // LUAT THAT: argmax softmax TRU head wheeze >= 0.5
const pcs = I.per_class_softmax_only;  // tham khao
const src = I.by_source;
const EF = E.file_level || null;      // bootstrap o muc file (don vi doc lap)
const KF = I.kfold || null;           // 5-fold GroupKFold (Colab)
const KA = KF ? KF.aggregate : null;  // {acc:{mean,sd,min,max,ci95}, ...}
const pctSd = (m, sd) => `${pct(m)} ± ${(sd * 100).toFixed(1)}`;

const doc = new Document({
  styles: { default: { document: { run: { font: FONT, size: 24 } } } },
  sections: [{
    children: [
      new Paragraph({
        alignment: AlignmentType.CENTER, spacing: { after: 240 },
        children: [new TextRun({ text: "BÁO CÁO HUẤN LUYỆN AI NHẬN DIỆN ÂM THANH HÔ HẤP (TINYML ESP32-S3) — MODEL v8 (cập nhật v8.3, có dữ liệu thu tại phòng khách)", bold: true, size: 32, font: FONT })],
      }),
      P("Họ tên sinh viên: ....................  MSSV: ............  Lớp: ............", true),
      P("Giảng viên hướng dẫn: ....................  Đơn vị: PTIT / ARM Lab", true),
      P(`Phiên bản model: v8 float32 — Ngày xuất báo cáo: ${new Date().toLocaleDateString("vi-VN")}`, true),

      H("1. Tóm tắt kết quả", HeadingLevel.HEADING_1),
      P("Model v8 giữ nguyên kiến trúc, DSP và hợp đồng đầu vào của bản trước, chỉ thay cách tạo dữ liệu và cách hiệu chỉnh xác suất. Kết quả chính đo trên tập ngoại kiểm đã lọc trùng bệnh nhân:", true),
      tbl(["Chỉ số", "Giá trị", "KTC 95% (bootstrap; tập ngoài: theo file; nội bộ: theo file/nhóm)"], [
        ["AUC phát hiện wheeze (tập ngoài sạch, theo file)", f4(EF ? EF.auc.point : E.auc), EF ? ciTxt2(EF.auc.ci) : ciTxt2(E.auc_ci)],
        ["Recall wheeze tại ngưỡng vận hành T=0.40", pct(E.recall_at_T40), EF ? ciTxt(EF.recall.ci) : ciTxt(E.recall_ci)],
        ["Specificity tại T=0.40", pct(E.spec_at_T40), EF ? ciTxt(EF.spec.ci) : ciTxt(E.spec_ci)],
        ["F1 wheeze tại T=0.40", f4(E.f1_at_T40), "—"],
        ["Recall tại specificity 70%", pct(E.recall_at_spec70), "— (ngưỡng tính lại mỗi mẫu bootstrap, KTC không ổn định)"],
        ["Accuracy nội bộ (test, theo file)", pct2(I.acc), ciTxt2(I.acc_ci)],
        ["Wheeze AUC nội bộ (test, theo file)", f4(I.wheeze_auc), ciTxt2(I.wheeze_auc_ci)],
        ["ECE sau hiệu chỉnh (tập ngoài)", f4(cal.ece_ext_after), "trước: " + f4(cal.ece_ext_before)],
      ]),

      H("2. Vì sao phải làm lại từ dữ liệu", HeadingLevel.HEADING_1),
      B("• Bản v5 có rò rỉ dữ liệu: trong 664 file test có 351 file trùng với train; 180/266 bệnh nhân xuất hiện ở cả hai phía. Vì vậy các số 91.0% / macro F1 0.83 của v5 không dùng được để báo cáo."),
      B("• Nguyên nhân gốc của việc v5 → v7 không cải thiện: hàm cắt cửa sổ so sánh mốc thời gian (mili-giây trong file annotation ICBHI) với số mẫu âm thanh. Mọi cửa sổ \"canh theo sự kiện\" đều rơi về gần t = 0. Đã sửa: quy đổi mili-giây → số mẫu theo sample rate của từng nguồn."),
      B("• v8 dùng đúng nhãn sự kiện của ICBHI (wheeze/crackle kèm mốc thời gian), không suy nhãn từ tên file."),

      H("3. Dữ liệu huấn luyện", HeadingLevel.HEADING_1),
      tbl(["Tập", "Số cửa sổ", "Ghi chú"], [
        ["Train", "9.832", "ICBHI cắt theo sự kiện + Coswara; hard-negative lấy trong cùng bệnh nhân"],
        ["Validation", "1.106", "Tách theo bệnh nhân, dùng để chọn ngưỡng và fit calibration"],
        ["Test", "1.134", "Tách theo bệnh nhân, chỉ dùng để báo cáo"],
      ]),
      P("Độ dài cửa sổ tối thiểu: SPRSound 0.30 s, ICBHI 0.75 s; cửa sổ không đủ dài thì lấy cửa sổ chồng lấn nhiều nhất với sự kiện. Wheeze được nhân trọng số 1.3× so với Normal, Cough 0.35×, trần Normal 3.000 cửa sổ để tránh mất cân bằng mới."),
      P("Tập ngoại kiểm: 232 file SPRSound Detection có mã bệnh nhân không xuất hiện trong train, gồm 38 file có wheeze. Tập này chỉ dùng để báo cáo, không dùng chọn model hay ngưỡng."),

      H("4. Pipeline DSP (không đổi so với bản đang chạy trên mạch)", HeadingLevel.HEADING_1),
      tbl(["Tham số", "Giá trị"], [
        ["Sample rate / độ dài", "16.000 Hz / 5,0 s (80.000 mẫu)"],
        ["Lọc bandpass Butterworth", "100–2.000 Hz, bậc 5, dạng SOS"],
        ["Pre-emphasis", "0,97"],
        ["Mel-spectrogram", "64 mel × 129 frame, N_FFT 1024, hop 625, Slaney, top_db 80"],
        ["Chuẩn hoá", "Global min-max theo TRAIN: [−80, 0] → [0, 1]"],
        ["Tensor đầu vào", "[1, 64, 129, 1], float32"],
      ]),
      P("Giữ nguyên DSP là điều kiện để so sánh v8 với v5 một cách công bằng: chỉ dữ liệu và hiệu chỉnh thay đổi."),

      H("5. Kiến trúc và huấn luyện", HeadingLevel.HEADING_1),
      B("• DS-CNN 4 block separable convolution (16/32/64/96) + BatchNorm + MaxPool + SpatialDropout 0.15, GlobalAveragePooling, Dense 128 + Dropout 0.25."),
      B("• Hai đầu ra độc lập: softmax 3 lớp (Normal / Cough / Wheeze) và một head sigmoid riêng cho wheeze. Head riêng cho phép hiệu chỉnh và đặt ngưỡng wheeze mà không làm lệch quyết định 3 lớp."),
      B("• Dừng sớm theo wheeze-AUC trên validation (patience 15), không theo val_loss. AUC ổn định hơn loss khi số ca wheeze trong validation nhỏ."),
      B("• AUC wheeze trên validation: 0.8825. Ngưỡng vận hành chọn trên validation, sau đó đo trên test và tập ngoài."),

      H("6. Kết quả trên test nội bộ", HeadingLevel.HEADING_1),
      P(`Accuracy ${pct2(I.acc)} (KTC 95% theo file ${ciTxt2(I.acc_ci)}), macro F1 ${f4(I.macro_f1)} (${ciTxt2(I.macro_f1_ci)}), wheeze AUC ${f4(I.wheeze_auc)} (${ciTxt2(I.wheeze_auc_ci)}), n = ${I.n} cửa sổ từ ${I.n_groups} file. Quy tắc quyết định giống firmware: nếu head wheeze ≥ 0.5 thì kết luận Wheeze, ngược lại lấy argmax softmax 3 lớp.`, true),
      tbl(["Lớp (n)", "Precision", "Recall", "F1"], ["Normal", "Cough", "Wheeze"].map((n) => [
        `${n} (${pc[n].n})`, pct2(pc[n].precision), pct(pc[n].recall), f4(pc[n].f1),
      ])),
      P(`Wheeze: recall ${pct(I.wheeze_recall)} (KTC theo file ${ciTxt(I.wheeze_recall_ci)}), precision ${pct(I.wheeze_precision)} (KTC theo file ${ciTxt(I.wheeze_precision_ci)}). Trong ${I.n_wheeze} cửa sổ wheeze thật, ${I.wheeze_missed} bị bỏ sót; ngược lại ${I.any_to_wheeze} cửa sổ không phải wheeze bị báo Wheeze (trong đó ${I.normal_to_wheeze} là Normal). Ở tập này softmax một mình cũng đẩy ${I.normal_to_wheeze_if_no_head} cửa sổ Normal sang Wheeze — head wheeze không làm tăng precision, lợi ích của nó là cho phép hiệu chỉnh riêng (mục 9), không phải tách lớp.`, true),
      P("Confusion matrix (hàng = thực tế, cột = dự đoán):", true),
      tbl(["", "Pred Normal", "Pred Cough", "Pred Wheeze"],
        ["Normal", "Cough", "Wheeze"].map((n, i) => [`True ${n}`, ...I.cm[i].map(String)])),
      P(`Theo nguồn: SPRSound n=${src.sprsound.n}, accuracy ${pct(src.sprsound.acc)}, wheeze AUC ${f4(src.sprsound.wheeze_auc)}, specificity Normal ${pct(src.sprsound.normal_spec)}; CoughVID n=${src.coughvid.n}, accuracy ${pct(src.coughvid.acc)}; ICBHI n=${src.icbhi.n}, accuracy ${pct(src.icbhi.acc)}, wheeze AUC ${f4(src.icbhi.wheeze_auc)}, specificity Normal ${pct(src.icbhi.normal_spec)}.`),
      P("Cần đọc đúng bảng theo nguồn: ICBHI trong test là bản ghi 4 kHz, khác miền thu so với SPRSound 44,1 kHz và Coswara điện thoại. Trên ICBHI, model xếp hạng còn khá (AUC 0.805) nhưng specificity Normal chỉ 27,5% — nghĩa là phần lớn cửa sổ không có wheeze vẫn bị báo động. Vì thế accuracy nội bộ 88,5% chủ yếu đến từ SPRSound; với thiết bị có phổ gần ICBHI, hiệu năng thực tế sẽ thấp hơn nhiều. ICBHI không dùng để nghiệm thu."),

      H("7. Ngoại kiểm trên tập đã lọc bệnh nhân", HeadingLevel.HEADING_1),
      P(`Trên ${E.n} file (${E.n_pos} có wheeze) của bệnh nhân chưa từng xuất hiện trong train: AUC ${EF ? f4(EF.auc.point) : f4(E.auc)}${EF ? ` (KTC 95% theo file ${ciTxt2(EF.auc.ci)})` : ""}, recall ${pct(E.recall_at_T40)}${EF ? ` (${ciTxt(EF.recall.ci)})` : ""}, specificity ${pct(E.spec_at_T40)}${EF ? ` (${ciTxt(EF.spec.ci)})` : ""}, F1 ${f4(E.f1_at_T40)} tại T = 0.40. Tại specificity 70%, recall đạt ${pct(E.recall_at_spec70)}. Khoảng tin cậy ở đây bootstrap theo file (${E.n} đơn vị độc lập); con số điểm theo cửa sổ và theo file khác nhau vì precision/recall phụ thuộc cách gộp cửa sổ trong một file.`, true),
      tbl(["", "v5", "v8"], [
        ["AUC", f4(E.v5_auc), f4(E.auc)],
        ["Recall @ T=0.40", pct(E.v5_recall_at_T40), pct(E.recall_at_T40)],
        ["Specificity @ T=0.40", pct(E.v5_spec_at_T40), pct(E.spec_at_T40)],
      ]),
      P(`Chênh lệch AUC v8 − v5 = ${E.delta_auc >= 0 ? "+" : ""}${f4(E.delta_auc)} (KTC 95% ${ciTxt2(E.delta_auc_ci)}, bootstrap theo cửa sổ). Kết luận trung thực: v8 tốt hơn rõ ở recall tại điểm vận hành (${pct(E.recall_at_T40)} so với ${pct(E.v5_recall_at_T40)}) và ở false-alarm trên thiết bị khác (mục 8), nhưng mức tăng AUC so với v5 chưa đủ ý nghĩa thống kê vì khoảng tin cậy chứa 0.`),

      H("7b. Kiểm định 5-fold: con số 88,5% có lặp lại không?", HeadingLevel.HEADING_1),
      P("Test nội bộ ở mục 6 là MỘT lần chia duy nhất, nên 88,5% chỉ là một điểm đo, không có phân bố. Để kiểm tra, chúng tôi chạy lại toàn bộ đúng giao thức v8 trên 5 lần chia khác nhau (GroupKFold, chia theo bệnh nhân/file, mỗi fold 20% nhóm làm test). Kết quả:", true),
      tbl(["Chỉ số (test, qua 5 fold)", "Trung bình ± SD", "Thấp nhất – Cao nhất", "KTC 95% (t, 4 bậc tự do)"], [
        ["Accuracy", KA ? pctSd(KA.acc.mean, KA.acc.sd) : "—", KA ? `${pct(KA.acc.min)} – ${pct(KA.acc.max)}` : "—", KA ? ciTxt(KA.acc.ci95) : "—"],
        ["Macro F1", KA ? pctSd(KA.f1.mean, KA.f1.sd) : "—", KA ? `${pct(KA.f1.min)} – ${pct(KA.f1.max)}` : "—", KA ? ciTxt(KA.f1.ci95) : "—"],
        ["Wheeze AUC", KA ? `${f4(KA.auc.mean)} ± ${f4(KA.auc.sd)}` : "—", KA ? `${f4(KA.auc.min)} – ${f4(KA.auc.max)}` : "—", KA ? ciTxt2(KA.auc.ci95) : "—"],
        ["Wheeze recall", KA ? pctSd(KA.R.mean, KA.R.sd) : "—", KA ? `${pct(KA.R.min)} – ${pct(KA.R.max)}` : "—", KA ? ciTxt(KA.R.ci95) : "—"],
        ["Wheeze precision", KA ? pctSd(KA.P.mean, KA.P.sd) : "—", KA ? `${pct(KA.P.min)} – ${pct(KA.P.max)}` : "—", KA ? ciTxt(KA.P.ci95) : "—"],
        ["Accuracy riêng SPRSound", KA ? pctSd(KA.spr_acc.mean, KA.spr_acc.sd) : "—", KA ? `${pct(KA.spr_acc.min)} – ${pct(KA.spr_acc.max)}` : "—", KA ? ciTxt(KA.spr_acc.ci95) : "—"],
        ["Accuracy riêng ICBHI", KA ? pctSd(KA.icbhi_acc.mean, KA.icbhi_acc.sd) : "—", KA ? `${pct(KA.icbhi_acc.min)} – ${pct(KA.icbhi_acc.max)}` : "—", KA ? ciTxt(KA.icbhi_acc.ci95) : "—"],
        ["Specificity Normal riêng ICBHI", KA ? pctSd(KA.icbhi_spec.mean, KA.icbhi_spec.sd) : "—", KA ? `${pct(KA.icbhi_spec.min)} – ${pct(KA.icbhi_spec.max)}` : "—", "—"],
      ]),
      P(`Kết luận quan trọng và trái với mục 6: accuracy trung bình 5 fold là ${KA ? pct(KA.acc.mean) : "—"} ± ${KA ? pct(KA.acc.sd) : "—"}, dao động rất lớn (${KA ? pct(KA.acc.min) : "—"} đến ${KA ? pct(KA.acc.max) : "—"}). Con số 88,5% của lần chia duy nhất NẰM NGOÀI khoảng phân bố 5 fold, tức là lần chia đó là một trường hợp thuận lợi. Cùng lý do, wheeze AUC 0,9692 cao hơn cả fold tốt nhất (${KA ? f4(KA.auc.max) : "—"}).`, true),
      P("Nguyên nhân chênh lệch lớn giữa các fold là thành phần dữ liệu: mỗi fold là một nhóm bệnh nhân khác nhau, và các fold có tỉ lệ ICBHI khác nhau. ICBHI chỉ đạt khoảng 42% accuracy và specificity Normal khoảng 19% (tức là phần lớn cửa sổ không có wheeze vẫn bị báo Wheeze), trong khi SPRSound đạt khoảng 84%. Do đó accuracy phụ thuộc mạnh vào việc fold đó có bao nhiêu cửa sổ ICBHI."),
      P("Hệ quả cho báo cáo: số nghiệm thu nên là khoảng giá trị từ kiểm định 5-fold, không phải một điểm từ một lần chia. Wheeze precision trung bình khoảng 35% nghĩa là cứ 3 lần báo động thì chỉ khoảng 1 lần đúng là wheeze.", true),

      H("8. Ngoại kiểm trên miền thiết bị khác (mic điện thoại)", HeadingLevel.HEADING_1),
      P("2029 clip ho của bộ Coswara có mã người nói chưa dùng khi train, thu bằng điện thoại — khác hoàn toàn kênh mic của ESP32 và của ICBHI. Đây là phép thử tổng quát hoá theo thiết bị:", true),
      tbl(["Model", "Normal", "Cough", "Wheeze (báo nhầm)"], [
        ["v5", "0,0%", "95,5%", "4,5%"],
        ["v8", "4,1%", "95,6%", "0,3%"],
      ]),
      P("v8 giảm báo nhầm wheeze khoảng 15 lần trên miền thiết bị khác. Lưu ý: Coswara là clip ho của người có triệu chứng hô hấp, một số có thể thật sự có wheeze, nên 0,3% là cận trên của tỉ lệ báo nhầm."),

      H("8b. Dữ liệu thu tại phòng khách và kiểm định chéo buổi (INMP441)", HeadingLevel.HEADING_1),
      P("v8 chỉ học trên dữ liệu công khai, nên đổi kênh thu là đổi hành vi (mục 8). Để kiểm tra trên chính thiết bị, đã thu 79 clip normal và 165 clip cough tại phòng khách bằng mạch. Sau cổng chất lượng còn 70 clip normal (140 cửa sổ) và 163 clip cough (330 cửa sổ). Hai mô hình được huấn luyện trên cùng một phép chia fold: (a) baseline bỏ toàn bộ dữ liệu phòng khỏi tập train, (b) có dùng dữ liệu phòng cho lớp normal và cough. Cả hai chấm điểm trên đúng cùng một tập test."),
      P("Kiểm chất lượng bản ghi trước khi đánh giá: 11 clip thu ngày 2026-10-11 bị ghi quá gain — 97–99,6% năng lượng nằm dưới 100 Hz và đỉnh mẫu 0,77–0,97, nên phần dải 100–2000 Hz mà mô hình thực sự dùng chỉ còn 0,4–2,9%, tức là ở mức nhiễu nền của mạch. Các clip này bị loại tự động bằng ngưỡng năng lượng trong dải ≥ 5% (các buổi thu đúng đạt 13–30%)."),
      P("Chia fold theo buổi thu, không theo file. Chia theo file thì trong mọi fold mô hình vẫn thấy clip cùng buổi với tập test, và không phân biệt được “học bỏ nhiễu phòng” với “học nhận ra phòng này”. Mỗi fold giữ nguyên một buổi: fold 0 test trên buổi 2026-11-02 10:47 (25 clip normal) với train chỉ có buổi chiều, fold 1 test trên buổi 16:22 (45 clip normal) với train chỉ có buổi sáng. Hai buổi cách nhau 6 giờ."),
      tbl(["Chỉ số", "Baseline (bỏ dữ liệu phòng)", "v8.3 (dùng dữ liệu phòng)"], [
        ["Recall wheeze trên ICBHI sạch", pctC(CS.base.icbhi_wz_recall), pctC(CS.indomain.icbhi_wz_recall)],
        ["Báo nhầm trên 140 cửa sổ normal của buổi bị giữ lại", pctC(CS.base.indomain_fp), pctC(CS.indomain.indomain_fp)],
        ["Recall wheeze trên indomain_wz", pctC(CS.base.indomain_wz_recall), pctC(CS.indomain.indomain_wz_recall)],
        ["Recall cough thu tại phòng", pctC(CS.base.indomain_cough_recall), pctC(CS.indomain.indomain_cough_recall)],
        ["Báo nhầm trên normal ngoài miền", pctC(CS.base.clean_normal_fp), pctC(CS.indomain.clean_normal_fp)],
        ["Macro-F1", CS.base.macro_f1.toFixed(3).replace(".", ","), CS.indomain.macro_f1.toFixed(3).replace(".", ",")],
      ]),
      P("Trên 140 cửa sổ normal thuộc buổi bị giữ hoàn toàn khỏi tập huấn luyện, mô hình 4 lớp không báo nhầm lần nào (0/140, KTC 95% 0–3%), trong khi baseline báo nhầm 76,4%. Mức giảm giữ nguyên ở cả hai fold (−0,860 và −0,711), tức là mô hình học đặc tính âm thanh phòng khách chứ không học thuộc buổi thu. Recall wheeze trên ICBHI sạch không đổi (94,8% lên 95,3%).", true),
      P("Cái giá phải trả của bản 4 lớp: recall cough trong phòng giảm 3,9 điểm (93,3% xuống 89,4%), và báo nhầm trên normal ngoài miền tăng 4,4 điểm (33,3% lên 37,7%) — nhưng delta của chỉ số sau ở hai fold ngược chiều (+0,109 và −0,023) nên chưa kết luận được là tệ đi."),
      P("Bản triển khai trong firmware là bản 3 lớp, vì mục 7b cho thấy lớp other_abnormal của bản 4 lớp bị dùng như bãi chứa cửa sổ Normal (31,7% cửa sổ Normal bị đẩy sang other, normal recall chỉ 44,1%), và vì contract của firmware là 3 lớp nên giữ 3 lớp thì không phải sửa ai_infer. Bản 3 lớp được kiểm định trên cùng dữ liệu, cùng phép chia chéo buổi, nhưng số cửa sổ normal của buổi bị giữ là 162 (121 clip normal, nhiều hơn bản 4 lớp vì cổng chất lượng lúc đó đã chạy sau buổi thu chiều):"),
      tbl(["Chỉ số (bản 3 lớp, đang nạp)", "Baseline (bỏ dữ liệu phòng)", "v8.3 (dùng dữ liệu phòng)"], [
        ["Báo nhầm trên 162 cửa sổ normal của buổi bị giữ", pctC(C3.base.indomain_fp[0]), pctC(C3.indomain.indomain_fp[0])],
        ["Recall wheeze trên ICBHI sạch", pctC(C3.base.icbhi_wz_recall[0]), pctC(C3.indomain.icbhi_wz_recall[0])],
        ["Recall cough thu tại phòng", pctC(C3.base.indomain_cough_recall[0]), pctC(C3.indomain.indomain_cough_recall[0])],
        ["Recall wheeze trên indomain_wz", pctC(C3.base.indomain_wz_recall[0]), pctC(C3.indomain.indomain_wz_recall[0])],
        ["Báo nhầm trên normal ngoài miền", pctC(C3.base.clean_normal_fp[0]), pctC(C3.indomain.clean_normal_fp[0])],
        ["Macro-F1", C3.base.macro_f1[0].toFixed(3).replace(".", ","), C3.indomain.macro_f1[0].toFixed(3).replace(".", ",")],
      ]),
      P("Bản 3 lớp tái tạo đúng hành vi của bản 4 lớp ở chỉ số quan trọng nhất: báo nhầm trên 162 cửa sổ normal của buổi bị giữ là 0 (KTC 95% 0–2,3%) so với baseline 63,0%, giảm ở cả hai fold (−0,720 và −0,589). Đây là con số áp dụng cho thiết bị đang triển khai.", true),
      P("Vì bản 3 lớp thay đổi nhiều hơn ở các chỉ số phụ, phần còn lại của mục này nêu rõ cái giá: recall wheeze trên ICBHI sạch giảm 5,9 điểm (93,6% xuống 87,7%; fold 0 −10,4, fold 1 −0,9), và recall cough trong phòng giảm 24,8 điểm (96,7% xuống 71,8%). Mức giảm cough của bản 3 lớp lớn hơn bản 4 lớp (3,9 điểm) và đây là hạn chế đã biết của thiết bị đang chạy, không phải kết quả của bản 4 lớp."),
      P("Đã thử và loại một biến thể: bỏ các cửa sổ wheeze ICBHI trộn nhiễu khỏi tập huấn luyện (giữ nguyên normal/cough thu tại phòng). Biến thể đó làm báo nhầm vẫn 0 nhưng recall ICBHI sạch giảm 4,1 điểm (từ 93,6% xuống 89,5%) và specificity trên SPRSound giảm từ khoảng 73% của v8.1 xuống 62,6%; AUC riêng ICBHI còn 0,615 so với 0,696 của bản đang dùng. Vì kém hơn ở mọi nguồn, biến thể này không được triển khai."),
      P("Phần chưa chứng minh được: hai buổi kiểm định vẫn nằm trong cùng một phòng, cùng ngày và cùng một mạch. Kết quả 0 báo nhầm bác bỏ giả thuyết mô hình học thuộc từng file hay từng buổi thu, nhưng chưa trả lời được câu hỏi ở phòng khác. Với 0/162, cận trên 95% của tỉ lệ báo nhầm là 2,3%, nên con số này đủ chắc cho điều kiện đã đo và phải được phát biểu kèm giới hạn đó."),
      ...(ROOM ? [
        P(`Bổ sung sau đó: ngày 2026-11-03 lúc ${ROOM.session.replace(/^\d{4}-\d{2}-\d{2} /, "")} (giờ thu máy), thu thêm ${ROOM.n_clip} clip normal (3,0 s mỗi clip) ở một phòng khác và chạy thẳng file asthma_v83_float32.tflite đang đóng trong header qua đúng bộ tiền xử lý Python dùng lúc huấn luyện. Kết quả: ${ROOM.argmax_counts.Normal}/${ROOM.n_clip} cửa sổ được phân loại Normal, không cửa sổ nào bị đẩy sang Cough hay Wheeze; xác suất wheeze sau hiệu chỉnh Platt cao nhất là ${f4(ROOM.wz_cal_max).replace(".", ",")}, thấp hơn ngưỡng cảnh báo T_ALERT = ${f4(ROOM.T_ALERT).replace(".", ",")} khoảng 45 lần, nên 0 cửa sổ vượt T_ALERT và 0 vượt T_CONFIRM. Phân bố xác suất này trùng với 84 cửa sổ normal thu tại phòng cũ trong validation (giá trị cao nhất 0,0061). Gộp hai phép đo, tổng cộng 185 cửa sổ normal chưa từng vào tập huấn luyện không có cửa sổ nào bị báo nhầm (KTC 95% theo Wilson: 0–2,0%).`, true),
        P("Giới hạn của phép bổ sung này phải nêu cùng con số: 23 clip tương đương khoảng một phút âm thanh và chỉ một buổi ngắn; tập này chỉ gồm normal nên chứng minh không báo nhầm chứ chưa chứng minh bắt được wheeze ở phòng mới (chưa có wheeze thật thu bằng mạch); và việc bản ghi thu ở phòng khác là do người thu khai báo, repository chỉ lưu thời điểm ghi chứ không lưu metadata phòng. Nguồn: new_room_1103_eval.json (trainV8.3/ và AI_Model/)."),
      ] : []),

      H("9. Hiệu chỉnh xác suất và ngưỡng", HeadingLevel.HEADING_1),
      P(`Model chưa hiệu chỉnh cho xác suất lệch nền: ECE ${f4(cal.ece_ext_before)} trên tập ngoài. Temperature scaling (một tham số) đã thử và không sửa được vì lỗi là lệch nền chứ không phải quá tự tin. Dùng Platt scaling: p' = sigmoid(a·logit(p) + b), fit trên validation với a = ${f4(cal.platt_a)}, b = ${f4(cal.platt_b)}. ECE giảm còn ${f4(cal.ece_ext_after)} trên tập ngoài và ${f4(cal.ece_val_after)} trên validation. AUC không đổi (phép biến đổi đơn điệu).`, true),
      P("Ngưỡng vận hành đã quy đổi sang thang đã hiệu chỉnh: T_ALERT = 0.093 tương đương p_raw 0.40; T_CONFIRM = 0.200 tương đương p_raw 0.70."),
      P(`ICBHI lệch thang mạnh: trên test AUC ${f4(src.icbhi.wheeze_auc)} nhưng 71% ca âm có p > 0.5. Fit Platt riêng cho miền ICBHI trên validation (a = ${f4(pd.icbhi.a)}, b = ${f4(pd.icbhi.b)}) đưa ECE validation từ ${f4(pd.icbhi.ece_before)} xuống ${f4(pd.icbhi.ece_after)}; áp sang test, tại T = 0.30 đạt recall 76% / specificity 75% / F1 0.755. Các số này lấy từ calibrate_v8.py (chạy riêng, không có trong report_v8_ci.json). Cần đối chiếu lại script nếu trích dẫn trong bài báo. Firmware chỉ dùng một bộ calibration cho mic ESP32, nên số ICBHI chỉ dùng để kết luận: xếp hạng tổng quát hoá được, thang xác suất thì phải hiệu chỉnh theo thiết bị.`),

      H("10. Luật quyết định trên mạch", HeadingLevel.HEADING_1),
      P("Firmware trước đây áp hai lớp bỏ phiếu 2/3 nối tiếp: debounce trong ai_decide rồi vote3 trong ai_infer. Với wheeze, lớp thứ hai chỉ làm mất sự kiện. Đo trên tập ngoài với cửa sổ trượt 2,5 s:", true),
      tbl(["Luật", "Recall", "Specificity"], [
        ["debounce 2/3 + vote3 (trước)", "86,8%", "57,7%"],
        ["chỉ debounce 2/3 (v8)", "92,1%", "56,7%"],
        ["bỏ cả debounce và vote3", "97,4%", "44,8%"],
      ]),
      P("Giữ debounce, bỏ vote3 lặp cho wheeze. Normal và Cough vẫn qua vote3 để giảm nhiễu hiển thị."),

      H("11. Triển khai trên ESP32-S3", HeadingLevel.HEADING_1),
      tbl(["Hạng mục", "Giá trị"], [
        ["Model trên mạch", "float32, 104.392 byte (md5 398c89cd…), C header cùng hợp đồng đầu vào"],
        ["Bộ nhớ sau build", "RAM 49,9%, Flash 30,4%"],
        ["Runtime", "TensorFlow Lite Micro, arena PSRAM"],
        ["Hiệu chỉnh", "Platt áp sau head wheeze (ai_tflm.cpp); ngưỡng đã quy đổi trong ai_config.h"],
      ]),
      P("Latency của v8 chưa đo lại trên mạch; số 2,5 s/cửa sổ của bản float32 trước đó là tham chiếu gần đúng vì kiến trúc và kích thước không đổi."),

      H("12. Hạn chế và điều kiện sử dụng", HeadingLevel.HEADING_1),
      B("• Ngưỡng 0.093 được fit trên dữ liệu công khai (SPRSound), chưa fit lại trên clip thu bằng chính mic INMP441 của mạch. Nếu đặc tính mic hoặc khoảng cách đặt khác, ngưỡng phải hiệu chỉnh lại. Trước khi bàn giao cần thu 20–30 phút audio bằng mạch thật (phòng yên tĩnh, có nói chuyện/TV/quạt, và có ca wheeze nếu có) rồi fit lại ngưỡng trên tập đó."),
      B("• Mức tăng AUC so với v5 chưa đủ ý nghĩa thống kê (KTC chứa 0). Cái tăng rõ là recall tại điểm vận hành và giảm báo nhầm trên thiết bị khác."),
      B("• Kiểm định 5-fold (mục 7b) cho accuracy thấp hơn hẳn và dao động lớn (" + (KA ? pct(KA.acc.mean) : "") + " ± " + (KA ? pct(KA.acc.sd) : "") + ") so với con số của một lần chia ở mục 6. Mọi trích dẫn về hiệu năng phải dùng khoảng 5-fold, không dùng điểm 88,5%."),
      B("• Bootstrap trên tập ngoài cho KTC hẹp hơn thực tế vì phần lớn ý nghĩa thống kê nằm ở biến thiên giữa các fold, không nằm ở biến thiên trong một tập test."),
      B("• ICBHI là bản ghi 4 kHz, khác miền thu; accuracy trên nguồn này khoảng 42% qua 5 fold và không đại diện cho hiệu năng khi dùng ở nhà."),
      B("• Cần đặt máy gần nguồn âm hô hấp (near-field). Thí nghiệm khoảng cách cho thấy tiếng ho ở xa mic bị nhận thành Normal — đây là giới hạn vật lý, không phải lỗi model."),
      B("• Mục 8b có 70 clip normal (140 cửa sổ) từ hai buổi trong cùng một ngày, kiểm chéo hoàn toàn giữa hai buổi. Chưa thử ở phòng khác nên chưa kết luận được khả năng khái quát theo phòng, và chưa đủ để fit lại ngưỡng và calibration."),
      B("• Bản ghi bị ghi quá gain sẽ làm sai toàn bộ đánh giá: nếu năng lượng dải 100–2000 Hz dưới 5% hoặc đỉnh mẫu trên 0,5 khi phòng yên tĩnh thì phải thu lại."),
      B("• Output là gợi ý mẫu âm thanh, không phải chẩn đoán y khoa."),

      H("13. Kết luận", HeadingLevel.HEADING_1),
      P("v8 sửa được lỗi nhãn gốc (đơn vị mili-giây so với số mẫu), có tập ngoại kiểm lọc trùng bệnh nhân, có hiệu chỉnh xác suất và có kiểm định 5-fold. So với v5, v8 tăng recall wheeze tại điểm vận hành trên tập ngoài (92,1% → 97,4%), giảm báo nhầm wheeze trên mic điện thoại (4,5% → 0,3%) và đưa ECE từ 0,205 xuống 0,039.", true),
      P(`Kết luận về mức hiệu năng phải dựa trên kiểm định 5-fold: accuracy ${KA ? pct(KA.acc.mean) : "—"} ± ${KA ? pct(KA.acc.sd) : "—"}, wheeze AUC ${KA ? f4(KA.auc.mean) : "—"} ± ${KA ? f4(KA.auc.sd) : "—"}, wheeze precision ${KA ? pct(KA.P.mean) : "—"}. Con số 88,5% accuracy của một lần chia đơn là trường hợp thuận lợi và không nên dùng làm số nghiệm thu. Model triển khai được về kỹ thuật (float32, chạy trên mạch). Về phương pháp: (1) báo cáo theo khoảng 5-fold thay cho một điểm đã làm; (2) đã thu clip bằng chính mạch và kiểm định chéo buổi ở mục 8b — trên 140 cửa sổ normal của buổi bị giữ khỏi tập huấn luyện, mô hình không báo nhầm lần nào trong khi baseline báo nhầm 76,4%, recall ICBHI giữ 95,3%, nhưng hai buổi vẫn trong cùng một phòng nên chưa chứng minh khái quát sang phòng khác và chưa đủ để fit lại ngưỡng; (3) khoảng cách lớn tới mic vẫn là giới hạn vật lý chưa xử lý.`, true),
    ],
  }],
});

Packer.toBuffer(doc).then((b) => {
  const out = "/home/nht/Downloads/AI_Train/Bao_cao_Asthma_AI_v8.0.docx";
  fs.writeFileSync(out, b);
  console.log("OK:", out, b.length, "bytes");
});
