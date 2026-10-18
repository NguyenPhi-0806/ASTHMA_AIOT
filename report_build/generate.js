const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  ImageRun, PageBreak, Header, Footer, PageNumber, NumberFormat,
  AlignmentType, HeadingLevel, WidthType, BorderStyle, ShadingType,
  SectionType, TableLayoutType, TableOfContents,
} = require("docx");
const fs = require("fs");

// ============ PALETTE MC-1 (Medical Blue) ============
const P = {
  bg: "F5F8FC", primary: "1A5276", accent: "2E86C1",
  titleColor: "1A5276", subtitleColor: "606060", metaColor: "707070", footerColor: "A0A0A0",
  table: { headerBg: "2E86C1", headerText: "FFFFFF", accentLine: "1A5276", innerLine: "D0DDE8", surface: "EDF3F8" },
};
const FONT = { ascii: "Times New Roman", eastAsia: "Times New Roman" };
const NB = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const noBorders = { top: NB, bottom: NB, left: NB, right: NB };
const allNoBorders = { top: NB, bottom: NB, left: NB, right: NB, insideHorizontal: NB, insideVertical: NB };

// ============ DATA ============
function parseCsv(text) {
  const lines = text.trim().split("\n").map(l => l.replace(/\r/g, ""));
  const head = lines[0].split(",");
  return lines.slice(1)
    .map(l => {
      const vals = l.split(",");
      const o = {};
      head.forEach((h, i) => o[h] = vals[i]);
      return o;
    })
    .filter(o => !Number.isNaN(parseInt(o.epoch, 10)));
}
const logRows = parseCsv(fs.readFileSync("/home/nht/Downloads/github_H-Thanh0603/AI_Train/Train_last/reports/training_log.csv", "utf8"));
const f1 = (x) => (parseFloat(x) * 100).toFixed(2);
const f4 = (x) => parseFloat(x).toFixed(4);
const best = logRows.reduce((a, b) => parseFloat(a.val_loss) < parseFloat(b.val_loss) ? a : b);
const last = logRows[logRows.length - 1];
const fLR = (x) => { const v = parseFloat(x); return v < 0.001 ? v.toFixed(6) : v.toFixed(4); };
const fmtInt = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
// chặn cứng số liệu sai: nếu val_loss bị NaN (parser lỗi) thì dừng ngay
if (!logRows.length || logRows.some(r => Number.isNaN(parseFloat(r.val_loss)))) {
  throw new Error("training_log.csv parse sai — có giá trị val_loss không hợp lệ!");
}
console.log("Số epoch:", logRows.length,
  "| best epoch:", parseInt(best.epoch) + 1,
  "| val_acc:", f1(best.val_accuracy) + "%",
  "| val_loss:", f4(best.val_loss));

// ============ HELPERS ============
function heading(text, level) {
  return new Paragraph({
    heading: level,
    spacing: { before: level === HeadingLevel.HEADING_1 ? 360 : 240, after: 140, line: 312 },
    children: [new TextRun({ text, bold: true, color: P.primary, font: FONT })],
  });
}
function body(text, opts = {}) {
  return new Paragraph({
    alignment: AlignmentType.JUSTIFIED,
    indent: { firstLine: 480 },
    spacing: { line: 312, after: opts.after || 80 },
    children: runs(text),
  });
}
// **bold** inline support
function runs(text) {
  const parts = text.split("**");
  return parts.map((t, i) => new TextRun({ text: t, bold: i % 2 === 1, size: 24, color: "000000", font: FONT }));
}
function tableTitle(text) {
  return new Paragraph({
    keepNext: true, alignment: AlignmentType.CENTER,
    spacing: { before: 160, after: 80, line: 312 },
    children: [new TextRun({ text, bold: true, size: 21, color: P.primary, font: FONT })],
  });
}
function figCaption(text) {
  return new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 60, after: 200, line: 312 },
    children: [new TextRun({ text, size: 21, color: "606060", italics: true, font: FONT })],
  });
}
function figure(path, widthPx, caption) {
  const buf = fs.readFileSync(path);
  // đọc kích thước PNG từ header (byte 16-24)
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20);
  const height = Math.round(widthPx * h / w);
  return [
    new Paragraph({
      keepNext: true, alignment: AlignmentType.CENTER, spacing: { before: 120 },
      children: [new ImageRun({ data: buf, transformation: { width: widthPx, height }, type: "png" })],
    }),
    figCaption(caption),
  ];
}
function dataTable(headers, rows, widths) {
  const mk = (text, isHeader, w, align) => new TableCell({
    width: { size: w, type: WidthType.PERCENTAGE },
    shading: isHeader ? { type: ShadingType.CLEAR, fill: P.table.headerBg } : undefined,
    margins: { top: 60, bottom: 60, left: 120, right: 120 },
    children: [new Paragraph({
      alignment: align || AlignmentType.LEFT,
      spacing: { line: 276 },
      children: [new TextRun({
        text: String(text), bold: isHeader, size: 21,
        color: isHeader ? P.table.headerText : "000000", font: FONT,
      })],
    })],
  });
  return new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    borders: {
      top: { style: BorderStyle.SINGLE, size: 2, color: P.table.accentLine },
      bottom: { style: BorderStyle.SINGLE, size: 2, color: P.table.accentLine },
      left: NB, right: NB,
      insideHorizontal: { style: BorderStyle.SINGLE, size: 1, color: P.table.innerLine },
      insideVertical: NB,
    },
    rows: [
      new TableRow({ tableHeader: true, cantSplit: true, children: headers.map((h, i) => mk(h, true, widths[i])) }),
      ...rows.map(r => new TableRow({ cantSplit: true, children: r.map((c, i) => mk(c, false, widths[i])) })),
    ],
  });
}

// ============ COVER R1 ============
function calcTitleLayout(title, maxWidthTwips, preferredPt = 40, minPt = 24) {
  const charWidth = (pt) => pt * 11; // chữ Latin
  const charsPerLine = (pt) => Math.floor(maxWidthTwips / charWidth(pt));
  const split = (t, cpl) => {
    if (t.length <= cpl) return [t];
    const words = t.split(" ");
    const lines = []; let cur = "";
    for (const w of words) {
      if ((cur + " " + w).trim().length > cpl && cur) { lines.push(cur.trim()); cur = w; }
      else cur = (cur + " " + w).trim();
    }
    if (cur) lines.push(cur);
    if (lines.length > 1 && lines[lines.length - 1].length <= 2) {
      const lastL = lines.pop(); lines[lines.length - 1] += " " + lastL;
    }
    return lines;
  };
  let titlePt = preferredPt, lines;
  while (titlePt >= minPt) {
    lines = split(title, charsPerLine(titlePt));
    if (lines.length <= 3) break;
    titlePt -= 2;
  }
  if (!lines || lines.length > 3) { lines = split(title, charsPerLine(minPt)); titlePt = minPt; }
  return { titlePt, titleLines: lines };
}
function calcCoverSpacing(p) {
  const { titleLineCount = 1, titlePt = 36, hasSubtitle = false, hasEnglishLabel = false,
    metaLineCount = 0, fixedHeight = 800, pageHeight = 16838 } = p;
  const SAFETY = 1200;
  const usable = pageHeight - SAFETY;
  const contentH = titleLineCount * (titlePt * 23 + 200) + (hasSubtitle ? (12 * 23 + 600) : 0) +
    (hasEnglishLabel ? (9 * 23 + 600) : 0) + metaLineCount * (10 * 23 + 100) + fixedHeight + 3 * 300;
  const remaining = Math.max(usable - contentH, 400);
  const FOOTER_MIN = 800;
  const rawTop = Math.floor(remaining * 0.45), rawBottom = Math.floor(remaining * 0.45);
  const bottomSpacing = Math.max(rawBottom, FOOTER_MIN);
  const topSpacing = Math.max(rawTop - Math.max(0, FOOTER_MIN - rawBottom), 400);
  return { topSpacing, bottomSpacing };
}
function buildCoverR1(cfg) {
  const padL = 1200, padR = 800;
  const availableWidth = 11906 - padL - padR - 300;
  const { titlePt, titleLines } = calcTitleLayout(cfg.title, availableWidth, 40, 24);
  const titleSize = titlePt * 2;
  const sp = calcCoverSpacing({
    titleLineCount: titleLines.length, titlePt,
    hasSubtitle: !!cfg.subtitle, hasEnglishLabel: !!cfg.englishLabel,
    metaLineCount: (cfg.metaLines || []).length, fixedHeight: 400,
  });
  const accentLeft = { style: BorderStyle.SINGLE, size: 8, color: P.accent, space: 12 };
  const children = [];
  children.push(new Paragraph({ spacing: { before: sp.topSpacing } }));
  if (cfg.englishLabel) {
    children.push(new Paragraph({
      indent: { left: padL, right: padR }, spacing: { after: 500 },
      border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: P.accent, space: 8 } },
      children: [new TextRun({ text: cfg.englishLabel.split("").join("  "), size: 18, color: P.accent, font: { ascii: "Arial" }, characterSpacing: 40 })],
    }));
  }
  titleLines.forEach((line, i) => {
    children.push(new Paragraph({
      indent: { left: padL },
      spacing: { after: i < titleLines.length - 1 ? 100 : 300, line: Math.ceil(titlePt * 23), lineRule: "atLeast" },
      children: [new TextRun({ text: line, size: titleSize, bold: true, color: P.titleColor, font: { ascii: "Arial", eastAsia: "Arial" } })],
    }));
  });
  if (cfg.subtitle) {
    children.push(new Paragraph({
      indent: { left: padL }, spacing: { after: 800, line: 312 },
      children: [new TextRun({ text: cfg.subtitle, size: 24, color: P.subtitleColor, font: { ascii: "Arial", eastAsia: "Arial" } })],
    }));
  }
  for (const line of (cfg.metaLines || [])) {
    children.push(new Paragraph({
      indent: { left: padL + 200 }, spacing: { after: 80, line: 312 },
      border: { left: accentLeft },
      children: [new TextRun({ text: line, size: 24, color: P.metaColor, font: { ascii: "Arial", eastAsia: "Arial" } })],
    }));
  }
  children.push(new Paragraph({ spacing: { before: sp.bottomSpacing } }));
  children.push(new Paragraph({
    indent: { left: padL, right: padR },
    border: { top: { style: BorderStyle.SINGLE, size: 2, color: P.accent, space: 8 } },
    spacing: { before: 200 },
    children: [
      new TextRun({ text: cfg.footerLeft || "", size: 16, color: P.footerColor, font: { ascii: "Arial" } }),
      new TextRun({ text: "                                        " }),
      new TextRun({ text: cfg.footerRight || "", size: 16, color: P.footerColor, font: { ascii: "Arial" } }),
    ],
  }));
  return [new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    layout: TableLayoutType.FIXED,
    borders: allNoBorders,
    rows: [new TableRow({
      height: { value: 16838, rule: "exact" },
      children: [new TableCell({ shading: { type: ShadingType.CLEAR, fill: P.bg }, borders: noBorders, children })],
    })],
  })];
}

// ============ CONTENT ============
const T = "/home/nht/Downloads/github_H-Thanh0603/AI_Train/Train_last";

const tocSection = [
  new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { before: 480, after: 360 },
    children: [new TextRun({ text: "MỤC LỤC", bold: true, size: 32, color: P.primary, font: FONT })],
  }),
  new TableOfContents("Muc luc", { hyperlink: true, headingStyleRange: "1-3" }),
  new Paragraph({
    spacing: { before: 200 },
    children: [new TextRun({
      text: "Ghi chú: Mục lục được sinh bằng field code. Sau khi chỉnh sửa tài liệu, vui lòng nhấp chuột phải vào mục lục và chọn \"Update Field\" để cập nhật số trang.",
      italics: true, size: 18, color: "888888", font: FONT,
    })],
  }),
  new Paragraph({ children: [new PageBreak()] }),
];

const bodyChildren = [];

// ---- 1. Tóm tắt ----
bodyChildren.push(heading("1. Tóm tắt báo cáo", HeadingLevel.HEADING_1));
bodyChildren.push(body(
  "Báo cáo này tổng hợp kết quả lần huấn luyện gần nhất của mô hình trí tuệ nhân tạo (AI) nhận diện âm thanh hô hấp, phục vụ hệ thống IoT chẩn đoán hỗ trợ hen suyễn trên nền phần cứng ESP32-S3. Toàn bộ số liệu được trích xuất từ thư mục sản phẩm huấn luyện Train_last, bao gồm nhật ký huấn luyện (training_log.csv), mô hình Keras gốc, mô hình lượng tử hóa INT8 (TensorFlow Lite) và bộ header C phục vụ nhúng vào firmware."
));
bodyChildren.push(body(
  `Mô hình DS-CNN ba lớp (Normal / Cough / Wheeze) được huấn luyện tối đa 150 epoch với cơ chế dừng sớm (EarlyStopping); quá trình thực tế chạy **55 epoch** và trọng số tốt nhất được lưu tại **epoch thứ 37**, đạt độ chính xác tập kiểm định **${f1(best.val_accuracy)}%** (val_loss ${f4(best.val_loss)}). Mô hình sau lượng tử hóa INT8 có kích thước **${fmtInt(45872)} byte (khoảng 44.8 KB)**, giảm khoảng **8 lần** so với bản gốc ${fmtInt(367565)} byte, đáp ứng ràng buộc bộ nhớ của ESP32-S3.`
));
bodyChildren.push(body(
  "Kết quả cho thấy mục tiêu độ chính xác tối thiểu 85% nêu trong đề cương đã đạt được ở tập kiểm định. Tuy nhiên, các chỉ số trên tập kiểm thử (test) và đặc biệt là độ nhạy (Sensitivity) của lớp Wheeze — lớp cảnh báo sớm quan trọng nhất — cần được chạy lại từ cell đánh giá (Bước 11) của notebook để có số liệu chính thức trước khi nghiệm thu."
));

// ---- 2. Mục tiêu & phạm vi ----
bodyChildren.push(heading("2. Mục tiêu và phạm vi báo cáo", HeadingLevel.HEADING_1));
bodyChildren.push(body(
  "Mục tiêu của bài toán là xây dựng mô hình phân loại tín hiệu âm thanh hô hấp thành ba lớp: bình thường (Normal), ho (Cough) và thở rít (Wheeze), với độ chính xác tối thiểu 85% theo đề cương, đồng thời bảo đảm mô hình đủ nhẹ để lượng tử hóa INT8 và chạy trực tiếp trên vi điều khiển ESP32-S3."
));
bodyChildren.push(body(
  "Phạm vi của báo cáo bao gồm: (i) mô tả cấu hình dữ liệu và pipeline xử lý tín hiệu số; (ii) kiến trúc mô hình và quy trình huấn luyện; (iii) diễn biến huấn luyện và các chỉ số thu được; (iv) kết quả lượng tử hóa INT8 và bộ sản phẩm đóng gói cho ESP32-S3. Báo cáo không bao gồm đánh giá lâm sàng trên bệnh nhân thật và không thay thế thẩm định y khoa."
));

// ---- 3. Dữ liệu & pipeline ----
bodyChildren.push(heading("3. Dữ liệu và pipeline xử lý tín hiệu số", HeadingLevel.HEADING_1));
bodyChildren.push(heading("3.1 Nguồn dữ liệu và chống rò rỉ dữ liệu", HeadingLevel.HEADING_2));
bodyChildren.push(body(
  "Theo cấu hình notebook huấn luyện, hệ thống nạp bộ dữ liệu ICBHI 2017 (Respiratory Sound Database) thông qua Kaggle Hub khi có khóa truy cập; nếu không có khóa, hệ thống chuyển sang dữ liệu mô phỏng (synthetic) chỉ nhằm kiểm chứng pipeline. Chế độ dữ liệu của lần chạy này: 【ICBHI thật / Synthetic — điền theo log Colab】."
));
bodyChildren.push(body(
  "Việc phân chia train/val/test theo tỷ lệ 80/10/10 sử dụng StratifiedGroupKFold nhóm theo bản ghi gốc, bảo đảm các đoạn âm thanh của cùng một bệnh nhân không xuất hiện đồng thời ở cả tập huấn luyện và tập kiểm thử (chống data leakage). Augmentation được thực hiện in-memory và chỉ trên tập train: mỗi mẫu gốc sinh 2 biến thể ngẫu nhiên từ 5 kỹ thuật (thêm nhiễu trắng, jitter biên độ, dịch thời gian zero-pad, dịch cao độ, kéo giãn thời gian)."
));
bodyChildren.push(heading("3.2 Cấu hình DSP đồng bộ với firmware", HeadingLevel.HEADING_2));
bodyChildren.push(body(
  "Toàn bộ tham số xử lý tín hiệu được cố định và đồng bộ 1:1 giữa notebook huấn luyện và header ai_config.h của firmware, gồm: lọc thông dải Butterworth dạng SOS (Second-Order Sections) bậc 5 trong dải 100–2000 Hz, pre-emphasis 0.97, và chuẩn hóa mel-dB về khoảng [-80, 0] dB. Bảng 1 tóm tắt cấu hình này."
));
bodyChildren.push(tableTitle("Bảng 1: Cấu hình DSP và đặc trưng đầu vào (theo ai_config.h)"));
bodyChildren.push(dataTable(
  ["Tham số", "Giá trị", "Ghi chú"],
  [
    ["Tần số lấy mẫu", "16.000 Hz", "AI_SAMPLE_RATE"],
    ["Độ dài cửa sổ", "5 giây (80.000 mẫu)", "AI_TOTAL_SAMPLES"],
    ["Lọc thông dải", "100 – 2000 Hz, bậc 5, SOS", "Bộ lọc ổn định số, dễ port sang C++"],
    ["Pre-emphasis", "0.97", "AI_PRE_EMPHASIS_COEF"],
    ["Số dải Mel", "64", "AI_N_MELS"],
    ["FFT / Hop length", "1024 / 625", "AI_N_FFT / AI_HOP_LENGTH"],
    ["Số khung phổ", "129", "AI_\u200BSPECTROGRAM_\u200BFRAMES"],
    ["Chuẩn hóa mel-dB", "[-80, 0] dB", "GLOBAL_MIN / GLOBAL_MAX"],
    ["Số lớp phân loại", "3 (Normal, Cough, Wheeze)", "AI_NUM_CLASSES"],
  ],
  [26, 30, 44]
));
bodyChildren.push(...figure(`${T}/reports/3_Class_Spectrogram_Comparison.png`, 560,
  "Hình 1: So sánh phổ mel của ba lớp âm thanh hô hấp (Normal / Cough / Wheeze)"));

// ---- 4. Kiến trúc ----
bodyChildren.push(heading("4. Kiến trúc mô hình DS-CNN", HeadingLevel.HEADING_1));
bodyChildren.push(body(
  "Mô hình sử dụng kiến trúc Depthwise Separable CNN (DS-CNN) gồm 4 khối SeparableConv2D, với GlobalAveragePooling2D thay thế lớp Flatten nhằm giảm mạnh số tham số và kích thước bộ nhớ khi nhúng. Tổng số tham số của mô hình là **69.910**; đầu vào là ma trận mel-spectrogram kích thước 64 × 129 × 1. Đặc trưng SpecAugment (2 mặt nã tần số, 4 mặt nã thời gian) được đặt ngay sau lớp Input và chỉ kích hoạt khi huấn luyện."
));
bodyChildren.push(tableTitle("Bảng 2: Kiến trúc DS-CNN chi tiết"));
bodyChildren.push(dataTable(
  ["Khối", "Thành phần", "Kích thước đầu ra"],
  [
    ["Input", "Mel-spectrogram 64 × 129 × 1", "(64, 129, 1)"],
    ["SpecAugment", "2 freq mask + 4 time mask (chỉ khi training)", "(64, 129, 1)"],
    ["Block 1", "SeparableConv2D 16, kernel 3×3, ReLU + BatchNorm + MaxPool 2×2", "(32, 64, 16)"],
    ["Block 2", "SeparableConv2D 32, kernel 3×3, ReLU + BatchNorm + MaxPool 2×2", "(16, 32, 32)"],
    ["Block 3", "SeparableConv2D 64, kernel 3×3, ReLU + BatchNorm + MaxPool 2×2", "(8, 16, 64)"],
    ["Block 4", "SeparableConv2D 96, kernel 3×3, ReLU + BatchNorm + MaxPool 2×2 + SpatialDropout 0.15", "(4, 8, 96)"],
    ["Phân loại", "GlobalAveragePooling2D → Dense 128 ReLU → Dropout 0.25 → Dense 3 Softmax", "(3,)"],
  ],
  [16, 56, 28]
));
bodyChildren.push(body(
  "Vì tập dữ liệu mất cân bằng giữa ba lớp, huấn luyện áp dụng trọng số lớp (class weight) tính theo cơ chế balanced, thể hiện ở Bảng 3: lớp Wheeze có trọng số cao nhất, phản ánh việc ưu tiên nhận đúng lớp cảnh báo sớm của bệnh hen suyễn."
));
bodyChildren.push(tableTitle("Bảng 3: Trọng số lớp áp dụng khi huấn luyện"));
bodyChildren.push(dataTable(
  ["Lớp", "Chỉ số", "Trọng số"],
  [
    ["Normal", "0", "0.6271"],
    ["Cough", "1", "1.2551"],
    ["Wheeze", "2", "1.6431"],
  ],
  [40, 25, 35]
));

// ---- 5. Quy trình huấn luyện ----
bodyChildren.push(heading("5. Quy trình huấn luyện", HeadingLevel.HEADING_1));
bodyChildren.push(body(
  "Mô hình được biên dịch với bộ tối ưu Adam (learning rate ban đầu 0.001) và hàm mất mát sparse categorical cross-entropy. Quá trình huấn luyện chạy trên Google Colab theo notebook Asthma_AI_Training_Colab.ipynb, với số epoch tối đa 150 và kích thước batch theo cấu hình notebook."
));
bodyChildren.push(body(
  "Năm callback giám sát và bảo vệ quá trình huấn luyện: (1) EarlyStopping theo val_loss với patience 18 và khôi phục trọng số tốt nhất; (2) ReduceLROnPlateau giảm learning rate một nửa khi val_loss ngừng cải thiện 6 epoch (learning rate thực tế đã giảm về 0.0001 ở giai đoạn cuối); (3) ModelCheckpoint lưu bản tốt nhất theo val_loss vào file .keras; (4) CSVLogger ghi nhật ký từng epoch; (5) TerminateOnNaN dừng huấn luyện nếu phát hiện giá trị NaN."
));

// ---- 6. Kết quả ----
bodyChildren.push(heading("6. Kết quả huấn luyện", HeadingLevel.HEADING_1));
bodyChildren.push(heading("6.1 Diễn biến huấn luyện", HeadingLevel.HEADING_2));
bodyChildren.push(body(
  `Huấn luyện chạy ${logRows.length} epoch (dừng sớm trước mốc 150 epoch). Trọng số tốt nhất theo val_loss đạt tại **epoch thứ ${parseInt(best.epoch) + 1}** với val_loss ${f4(best.val_loss)}; sau đó val_loss tăng nhẹ trở lại trong ${logRows.length - 1 - parseInt(best.epoch)} epoch liên tiếp nên cơ chế dừng sớm kích hoạt và trọng số tốt nhất được khôi phục. Learning rate giảm từ 0.001 xuống 0.0001 qua ReduceLROnPlateau.`
));
bodyChildren.push(tableTitle("Bảng 4: Chỉ số huấn luyện chính"));
bodyChildren.push(dataTable(
  ["Chỉ số", "Epoch tốt nhất (thứ " + (parseInt(best.epoch) + 1) + ")", "Epoch cuối (thứ " + (parseInt(last.epoch) + 1) + ")"],
  [
    ["Accuracy (train)", f1(best.accuracy) + "%", f1(last.accuracy) + "%"],
    ["Loss (train)", f4(best.loss), f4(last.loss)],
    ["Accuracy (validation)", f1(best.val_accuracy) + "%", f1(last.val_accuracy) + "%"],
    ["Loss (validation)", f4(best.val_loss), f4(last.val_loss)],
    ["Learning rate", fLR(best.learning_rate), fLR(last.learning_rate)],
  ],
  [34, 33, 33]
));
bodyChildren.push(body(
  "Điểm đáng chú ý là độ chính xác tập kiểm định (86.80%) cao hơn tập huấn luyện (82.89%) tại epoch tốt nhất. Hiện tượng này là hợp lý vì SpecAugment và Dropout chỉ kích hoạt khi huấn luyện, khiến mô hình bị \"làm khó\" trên tập train nhưng đánh giá đầy đủ năng lực trên tập kiểm định; mặt khác augmentation làm tập train đa dạng và khó hơn."
));
bodyChildren.push(...figure("/home/nht/Downloads/github_H-Thanh0603/AI_Train/report_build/training_curves.png", 560,
  "Hình 2: Diễn biến accuracy và loss theo epoch (trích từ training_log.csv)"));
bodyChildren.push(heading("6.2 Báo cáo đánh giá chi tiết", HeadingLevel.HEADING_2));
bodyChildren.push(body(
  "Hình 3 là báo cáo đánh giá tự động của lần chạy, bao gồm lịch sử huấn luyện, ma trận nhầm lẫn (confusion matrix) trên tập kiểm thử và đường cong ROC one-vs-rest cho ba lớp. Chỉ số Sensitivity/Specificity từng lớp được tính theo phương pháp one-vs-rest, trong đó lớp Wheeze là lớp cảnh báo sớm cần độ nhạy cao nhất."
));
bodyChildren.push(...figure(`${T}/reports/Model_Evaluation_Report.png`, 560,
  "Hình 3: Báo cáo đánh giá mô hình (lịch sử huấn luyện, confusion matrix, ROC one-vs-rest)"));

// ---- 7. Lượng tử hóa ----
bodyChildren.push(heading("7. Lượng tử hóa INT8 và đóng gói cho ESP32-S3", HeadingLevel.HEADING_1));
bodyChildren.push(body(
  "Mô hình tốt nhất được chuyển đổi sang định dạng TensorFlow Lite full-integer INT8 (post-training quantization) với bộ representative dataset cân bằng ba lớp. Tham số lượng tử ghi trong ai_config.h: input scale 0.003922 / zero-point -128 (tương ứng chuẩn hóa [0, 1] sang int8) và output scale 0.003906 / zero-point -128."
));
bodyChildren.push(tableTitle("Bảng 5: Bộ sản phẩm huấn luyện trong thư mục Train_last"));
bodyChildren.push(dataTable(
  ["Sản phẩm", "Định dạng", "Kích thước", "Vai trò"],
  [
    ["Asthma_3Class_Model.keras", "Keras (float32)", fmtInt(367565) + " B (~359 KB)", "Mô hình gốc, dùng cho huấn luyện lại"],
    ["Asthma_3Class_Int8.tflite", "TFLite INT8", fmtInt(45872) + " B (~44.8 KB)", "Mô hình chạy trên ESP32-S3"],
    ["Asthma_Model.h", "Mảng C header", fmtInt(291090) + " B (~284 KB)", "Nhúng trực tiếp vào firmware"],
    ["ai_config.h", "Header C", "908 B", "Tham số DSP + scale/zero-point đồng bộ"],
    ["training_log.csv", "CSV", "55 epoch", "Nhật ký huấn luyện đầy đủ"],
  ],
  [30, 20, 22, 28]
));
bodyChildren.push(body(
  `So với bản gốc, bản INT8 nhẹ hơn khoảng **8 lần** (${fmtInt(367565)} B → ${fmtInt(45872)} B), tương thích với ESP32-S3 (520 KB SRAM, flash ngoài). Trình tự triển khai tiếp theo là biên dịch mảng C trong Asthma_Model.h cùng Tensorflow Lite Micro vào firmware và kiểm thử đối chiếu đầu ra INT8 với kết quả notebook.`
));

// ---- 8. Phân tích & khuyến nghị ----
bodyChildren.push(heading("8. Phân tích, hạn chế và khuyến nghị", HeadingLevel.HEADING_1));
bodyChildren.push(heading("8.1 Hạn chế cần lưu ý", HeadingLevel.HEADING_2));
bodyChildren.push(body(
  "Thứ nhất, thư mục Train_last chưa lưu kết quả đánh giá trên tập test (accuracy, sensitivity, specificity từng lớp dạng số), do đó báo cáo này mới khẳng định kết quả ở mức tập kiểm định. Thứ hai, nếu lần chạy sử dụng dữ liệu synthetic thì kết quả chỉ có giá trị kiểm chứng pipeline, không thay thế đánh giá trên dữ liệu thật. Thứ ba, độ chính xác tập kiểm định 86.80% mới đạt ngưỡng tối thiểu của đề cương; lớp Wheeze có trọng số cân bằng cao nhất cho thấy lớp này khó phân loại nhất và cần được giám sát riêng qua Sensitivity."
));
bodyChildren.push(heading("8.2 Khuyến nghị", HeadingLevel.HEADING_2));
bodyChildren.push(body(
  "Các hành động khuyến nghị theo thứ tự ưu tiên: (1) chạy lại cell Bước 11 của notebook với model đã lưu để chốt số liệu tập test (Sensitivity/Specificity từng lớp, ROC-AUC) và cập nhật vào báo cáo này — người thực hiện: nhóm phát triển, ngay sau khi huấn luyện; (2) xác nhận và ghi rõ chế độ dữ liệu (ICBHI thật hay synthetic) của lần chạy trong biên bản nghiệm thu; (3) nếu Sensitivity lớp Wheeze dưới mục tiêu, tăng trọng số lớp hoặc tăng số biến thể augmentation cho lớp này rồi huấn luyện lại; (4) thực hiện kiểm thử đối chiếu INT8 trên thiết bị thật (Bước 13 notebook) để đo độ sai lệch sau lượng tử hóa trước khi tích hợp firmware."
));

// ---- 9. Kết luận ----
bodyChildren.push(heading("9. Kết luận", HeadingLevel.HEADING_1));
bodyChildren.push(body(
  "Lần huấn luyện gần nhất đã hoàn thành trọn vẹn pipeline từ dữ liệu đến sản phẩm nhúng: mô hình DS-CNN ba lớp đạt 86.80% độ chính xác tập kiểm định tại epoch thứ 37, đạt mục tiêu ≥85% của đề cương ở mức kiểm định; mô hình INT8 44.8 KB cùng bộ header C đã sẵn sàng cho ESP32-S3. Điều kiện để nghiệm thu là bổ sung số liệu đánh giá tập test và xác nhận chế độ dữ liệu theo khuyến nghị ở mục 8."
));

// ---- Phụ lục ----
bodyChildren.push(heading("Phụ lục A: Trích xuất nhật ký huấn luyện", HeadingLevel.HEADING_1));
bodyChildren.push(body(
  "Bảng 6 trích nhật ký huấn luyện tại các mốc 5 epoch, epoch tốt nhất và epoch cuối. Nhật ký đầy đủ 55 epoch nằm tại Train_last/reports/training_log.csv."
));
const idxs = [0, 4, 9, 14, 19, 24, 29, 34, 35, 36, 40, 44, 49, 54];
bodyChildren.push(tableTitle("Bảng 6: Nhật ký huấn luyện (trích xuất)"));
bodyChildren.push(dataTable(
  ["Epoch", "Accuracy", "Loss", "Val Accuracy", "Val Loss", "Learning rate"],
  idxs.map(i => {
    const r = logRows[i];
    const mark = (parseInt(r.epoch) === parseInt(best.epoch)) ? " *" : "";
    return [String(parseInt(r.epoch) + 1) + mark, f1(r.accuracy) + "%", f4(r.loss), f1(r.val_accuracy) + "%", f4(r.val_loss), fLR(r.learning_rate)];
  }),
  [14, 17, 17, 18, 17, 17]
));
bodyChildren.push(body(
  "(*) Epoch tốt nhất theo val_loss — trọng số này được ModelCheckpoint lưu và khôi phục cho lượng tử hóa.", { after: 200 }
));

// ============ ASSEMBLY ============
const pgSize = { width: 11906, height: 16838 };
const pgMargin = { top: 1440, bottom: 1440, left: 1701, right: 1417 };
const footerNum = () => new Footer({
  children: [new Paragraph({
    alignment: AlignmentType.CENTER,
    children: [new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "808080", font: FONT })],
  })],
});
const headerTitle = () => new Header({
  children: [new Paragraph({
    alignment: AlignmentType.CENTER,
    border: { bottom: { style: BorderStyle.SINGLE, size: 2, color: "D0DDE8", space: 4 } },
    children: [new TextRun({ text: "Báo cáo huấn luyện AI nhận diện âm thanh hô hấp — ESP32-S3", size: 18, color: "808080", font: FONT })],
  })],
});

const doc = new Document({
  creator: "AI_Train",
  title: "Báo cáo huấn luyện AI nhận diện âm thanh hô hấp",
  styles: {
    default: {
      document: {
        run: { font: FONT, size: 24, color: "000000" },
        paragraph: { spacing: { line: 312 } },
      },
      heading1: {
        run: { font: FONT, size: 32, bold: true, color: P.primary },
        paragraph: { spacing: { before: 360, after: 160, line: 312 }, outlineLevel: 0 },
      },
      heading2: {
        run: { font: FONT, size: 28, bold: true, color: P.primary },
        paragraph: { spacing: { before: 240, after: 120, line: 312 }, outlineLevel: 1 },
      },
      heading3: {
        run: { font: FONT, size: 24, bold: true, color: P.primary },
        paragraph: { spacing: { before: 200, after: 100, line: 312 }, outlineLevel: 2 },
      },
    },
  },
  sections: [
    { // Cover
      properties: { page: { size: pgSize, margin: { top: 0, bottom: 0, left: 0, right: 0 } } },
      children: buildCoverR1({
        title: "Báo cáo Huấn luyện Mô hình AI Nhận diện Âm thanh Hô hấp",
        subtitle: "Phân loại 3 lớp Normal / Cough / Wheeze — Tối ưu INT8 cho ESP32-S3",
        englishLabel: "AI TRAINING REPORT",
        metaLines: [
          "Dự án: AI IoT nhận diện hen suyễn trên nền ESP32-S3",
          "Mô hình: DS-CNN, 69.910 tham số, 3 lớp đầu ra",
          "Nền tảng huấn luyện: Google Colab (TensorFlow)",
          "Người thực hiện: 【Họ và tên】    Ngày: 30/08/2026",
        ],
        footerLeft: "Dự án AI Hen Suyễn — AI_Train",
        footerRight: "Tháng 8 / 2026",
      }),
    },
    { // TOC — Roman
      properties: {
        type: SectionType.NEXT_PAGE,
        page: { size: pgSize, margin: pgMargin, pageNumbers: { start: 1, formatType: NumberFormat.UPPER_ROMAN } },
      },
      footers: { default: footerNum() },
      children: tocSection,
    },
    { // Body — Arabic
      properties: {
        type: SectionType.NEXT_PAGE,
        page: { size: pgSize, margin: pgMargin, pageNumbers: { start: 1, formatType: NumberFormat.DECIMAL } },
      },
      headers: { default: headerTitle() },
      footers: { default: footerNum() },
      children: bodyChildren,
    },
  ],
});

Packer.toBuffer(doc).then(buf => {
  fs.writeFileSync("/home/nht/Downloads/github_H-Thanh0603/AI_Train/Bao_cao_huan_luyen_AI_Asthma_ESP32.docx", buf);
  console.log("Đã sinh docx OK");
});
