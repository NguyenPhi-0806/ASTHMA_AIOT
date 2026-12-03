package vn.asthmaaiot.asthma_app

import android.app.Application
import android.content.Context

/**
 * Bật Happy Eyeballs (RFC 8305) cho gRPC mà Firestore dùng để nối tới server.
 *
 * Vì sao cần: trên một số mạng di động (đã gặp với 4G Viettel), điện thoại được
 * cấp địa chỉ IPv6 nhưng IPv6 không ra được Internet — gói tin bị "nuốt", kết
 * nối treo chứ không báo lỗi. gRPC mặc định thử lần lượt từng địa chỉ, IPv6
 * trước; Firestore lại tự huỷ kênh sau 15 giây chưa nối được rồi thử lại từ đầu,
 * nên không bao giờ tới lượt IPv4 → app kẹt ở chế độ offline, chỉ hiện dữ liệu
 * cũ trong máy và báo thiết bị "Offline" dù thiết bị vẫn gửi dữ liệu đều.
 *
 * Happy Eyeballs thử địa chỉ kế tiếp (IPv4) sau ~250 ms nếu địa chỉ trước chưa
 * nối xong, nên mạng IPv6 hỏng không còn chặn được Firestore. Trình duyệt và các
 * app lớn cũng làm như vậy. gRPC đọc cờ qua System property khi khởi tạo lớp
 * cân bằng tải, nên phải đặt trước khi Firestore mở kết nối đầu tiên — Application
 * được tạo trước mọi Activity, Service và isolate Flutter.
 */
class AsthmaApplication : Application() {
    override fun attachBaseContext(base: Context) {
        enableGrpcHappyEyeballs()
        super.attachBaseContext(base)
    }

    companion object {
        fun enableGrpcHappyEyeballs() {
            // Bộ chọn kết nối "pick_first" mới (hỗ trợ Happy Eyeballs).
            System.setProperty("GRPC_EXPERIMENTAL_ENABLE_NEW_PICK_FIRST", "true")
            System.setProperty("GRPC_PF_USE_HAPPY_EYEBALLS", "true")
        }
    }
}
