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

const FONT = "Times New Roman";
const pct = (x, d = 1) => `${(x * 100).toFixed(d)}%`;
const pct2 = (x) => `${(x * 100).toFixed(2)}%`;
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
  return new Paragraph({ spacing: { after: 60 }, children: [new TextRun({ text, size: 24, font: FONT })] });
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
const pc = I.per_class;
const src = I.by_source;

const doc = new Document({
  styles: { default: { document: { run: { font: FONT, size: 24 } } } },
  sections: [{
    children: [
      new Paragraph({
        alignment: AlignmentType.CENTER, spacing: { after: 240 },
        children: [new TextRun({ text: "BÁO CÁO HUẤN LUYỆN AI NHẬN DIỆN ÂM THANH HÔ HẤP (TINYML ESP32-S3) — MODEL v8", bold: true, size: 32, font: FONT })],
      }),
      P("Họ tên sinh viên: ....................  MSSV: ............  Lớp: ............", true),
      P("Giảng viên hướng dẫn: ....................  Đơn vị: PTIT / ARM Lab", true),
      P(`Phiên bản model: v8 float32 — Ngày xuất báo cáo: ${new Date().toLocaleDateString("vi-VN")}`, true),

      H("1. Tóm tắt kết quả", HeadingLevel.HEADING_1),
      P("Model v8 giữ nguyên kiến trúc, DSP và hợp đồng đầu vào của bản trước, chỉ thay cách tạo dữ liệu và cách hiệu chỉnh xác suất. Kết quả chính đo trên tập ngoại kiểm đã lọc trùng bệnh nhân:", true),
      tbl(["Chỉ số", "Giá trị", "KTC 95% (bootstrap 10.000 lần)"], [
        ["AUC phát hiện wheeze (tập ngoài sạch)", f4(E.auc), ciTxt2(E.auc_ci)],
        ["Recall wheeze tại ngưỡng vận hành T=0.40", pct(E.recall_at_T40), ciTxt(E.recall_ci)],
        ["Specificity tại T=0.40", pct(E.spec_at_T40), ciTxt(E.spec_ci)],
        ["F1 wheeze tại T=0.40", f4(E.f1_at_T40), "—"],
        ["Recall tại specificity 70%", pct(E.recall_at_spec70), ciTxt(E.recall_at_spec70_ci)],
        ["Accuracy nội bộ (test)", pct2(I.acc), ciTxt2(I.acc_ci)],
        ["Wheeze AUC nội bộ (test)", f4(I.wheeze_auc), ciTxt2(I.wheeze_auc_ci)],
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
      P(`Accuracy ${pct2(I.acc)} (KTC 95% ${ciTxt2(I.acc_ci)}), macro F1 ${f4(I.macro_f1)} (${ciTxt2(I.macro_f1_ci)}), wheeze AUC ${f4(I.wheeze_auc)} (${ciTxt2(I.wheeze_auc_ci)}), n = ${I.n} cửa sổ.`, true),
      tbl(["Lớp (n)", "Precision", "Recall", "F1"], ["Normal", "Cough", "Wheeze"].map((n) => [
        `${n} (${pc[n].n})`, pct2(pc[n].precision), pct(pc[n].recall), f4(pc[n].f1),
      ])),
      P("Confusion matrix (hàng = thực tế, cột = dự đoán):", true),
      tbl(["", "Pred Normal", "Pred Cough", "Pred Wheeze"],
        ["Normal", "Cough", "Wheeze"].map((n, i) => [`True ${n}`, ...I.cm[i].map(String)])),
      P(`Theo nguồn: SPRSound n=${src.sprsound.n}, accuracy ${pct(src.sprsound.acc)}, wheeze AUC ${f4(src.sprsound.wheeze_auc)}; CoughVID n=${src.coughvid.n}, accuracy ${pct(src.coughvid.acc)}; ICBHI n=${src.icbhi.n}, accuracy ${pct(src.icbhi.acc)}, wheeze AUC ${f4(src.icbhi.wheeze_auc)}.`),
      P("Cần đọc đúng bảng theo nguồn: ICBHI trong test là bản ghi 4 kHz, khác miền thu so với SPRSound 44,1 kHz và Coswara điện thoại. Accuracy thấp trên ICBHI phản ánh lệch miền và lệch thang xác suất, không phải lỗi xếp hạng — AUC 0.805 vẫn khá (xem mục 9)."),

      H("7. Ngoại kiểm trên tập đã lọc bệnh nhân", HeadingLevel.HEADING_1),
      P(`Trên ${E.n} file (${E.n_pos} có wheeze) của bệnh nhân chưa từng xuất hiện trong train: AUC ${f4(E.auc)} (KTC 95% ${ciTxt2(E.auc_ci)}), recall ${pct(E.recall_at_T40)} (${ciTxt(E.recall_ci)}), specificity ${pct(E.spec_at_T40)} (${ciTxt(E.spec_ci)}), F1 ${f4(E.f1_at_T40)} tại T = 0.40. Tại specificity 70%, recall đạt ${pct(E.recall_at_spec70)}.`, true),
      tbl(["", "v5", "v8"], [
        ["AUC", f4(E.v5_auc), f4(E.auc)],
        ["Recall @ T=0.40", pct(E.v5_recall_at_T40), pct(E.recall_at_T40)],
        ["Specificity @ T=0.40", pct(E.v5_spec_at_T40), pct(E.spec_at_T40)],
      ]),
      P(`Chênh lệch AUC v8 − v5 = ${E.delta_auc >= 0 ? "+" : ""}${f4(E.delta_auc)}, KTC 95% ${ciTxt2(E.delta_auc_ci)}, tỉ lệ bootstrap v8 tốt hơn = ${pct(E.p_v8_better, 0)}. Kết luận trung thực: v8 tốt hơn rõ ở recall tại điểm vận hành (${pct(E.recall_at_T40)} so với ${pct(E.v5_recall_at_T40)}) và ở false-alarm trên thiết bị khác (mục 8), nhưng mức tăng AUC so với v5 chưa đủ ý nghĩa thống kê vì khoảng tin cậy chứa 0.`),

      H("8. Ngoại kiểm trên miền thiết bị khác (mic điện thoại)", HeadingLevel.HEADING_1),
      P("2029 clip ho của bộ Coswara có mã người nói chưa dùng khi train, thu bằng điện thoại — khác hoàn toàn kênh mic của ESP32 và của ICBHI. Đây là phép thử tổng quát hoá theo thiết bị:", true),
      tbl(["Model", "Normal", "Cough", "Wheeze (báo nhầm)"], [
        ["v5", "0,0%", "95,5%", "4,5%"],
        ["v8", "4,1%", "95,6%", "0,3%"],
      ]),
      P("v8 giảm báo nhầm wheeze khoảng 15 lần trên miền thiết bị khác. Lưu ý: Coswara là clip ho của người có triệu chứng hô hấp, một số có thể thật sự có wheeze, nên 0,3% là cận trên của tỉ lệ báo nhầm."),

      H("9. Hiệu chỉnh xác suất và ngưỡng", HeadingLevel.HEADING_1),
      P(`Model chưa hiệu chỉnh cho xác suất lệch nền: ECE ${f4(cal.ece_ext_before)} trên tập ngoài. Temperature scaling (một tham số) đã thử và không sửa được vì lỗi là lệch nền chứ không phải quá tự tin. Dùng Platt scaling: p' = sigmoid(a·logit(p) + b), fit trên validation với a = ${f4(cal.platt_a)}, b = ${f4(cal.platt_b)}. ECE giảm còn ${f4(cal.ece_ext_after)} trên tập ngoài và ${f4(cal.ece_val_after)} trên validation. AUC không đổi (phép biến đổi đơn điệu).`, true),
      P("Ngưỡng vận hành đã quy đổi sang thang đã hiệu chỉnh: T_ALERT = 0.093 tương đương p_raw 0.40; T_CONFIRM = 0.200 tương đương p_raw 0.70."),
      P(`ICBHI lệch thang mạnh: trên test AUC ${f4(src.icbhi.wheeze_auc)} nhưng 71% ca âm có p > 0.5. Fit Platt riêng cho miền ICBHI trên validation (a = ${f4(pd.icbhi.a)}, b = ${f4(pd.icbhi.b)}) đưa ECE validation từ ${f4(pd.icbhi.ece_before)} xuống ${f4(pd.icbhi.ece_after)}; áp sang test, tại T = 0.30 đạt recall 76% / specificity 75% / F1 0.755. Firmware chỉ dùng một bộ calibration cho mic ESP32, nên số ICBHI chỉ dùng để kết luận: xếp hạng tổng quát hoá được, thang xác suất thì phải hiệu chỉnh theo thiết bị.`),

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
      B("• Kết quả mới dựa trên một lần chia train/validation/test theo bệnh nhân. Chưa chạy 5-fold group cross-validation nên chưa có mean ± std qua các fold; KTC trong báo cáo là bootstrap trên tập test hiện có."),
      B("• ICBHI là bản ghi 4 kHz, khác miền thu; accuracy trên nguồn này thấp và không đại diện cho hiệu năng khi dùng ở nhà."),
      B("• Cần đặt máy gần nguồn âm hô hấp (near-field). Thí nghiệm khoảng cách cho thấy tiếng ho ở xa mic bị nhận thành Normal — đây là giới hạn vật lý, không phải lỗi model."),
      B("• Output là gợi ý mẫu âm thanh, không phải chẩn đoán y khoa."),

      H("13. Kết luận", HeadingLevel.HEADING_1),
      P("v8 là bản đầu tiên có số liệu đo trên tập ngoại kiểm đã lọc trùng bệnh nhân, có khoảng tin cậy, có kiểm tra trên miền thiết bị khác và có hiệu chỉnh xác suất. So với v5, v8 tăng recall phát hiện wheeze từ 92,1% lên 97,4% tại cùng ngưỡng (specificity 64,4% → 71,6%), giảm báo nhầm wheeze trên mic điện thoại từ 4,5% xuống 0,3%, và đưa ECE từ 0,205 xuống 0,039. Model đã ở trạng thái triển khai được; phần còn thiếu để nghiệm thu trên thiết bị là thu clip bằng chính mạch và fit lại ngưỡng.", true),
    ],
  }],
});

Packer.toBuffer(doc).then((b) => {
  const out = "/home/nht/Downloads/AI_Train/Bao_cao_Asthma_AI_v8.0.docx";
  fs.writeFileSync(out, b);
  console.log("OK:", out, b.length, "bytes");
});
