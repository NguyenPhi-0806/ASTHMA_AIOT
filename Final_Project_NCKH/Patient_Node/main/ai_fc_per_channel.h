#ifndef AI_FC_PER_CHANNEL_H
#define AI_FC_PER_CHANNEL_H
// Per-channel INT8 FullyConnected kernel override for ESP_TF 2.1.2 (TFLM).
//
// Why this is required (proven on ESP32-S3 silicon via Tier-1 parity harness):
//   ESP_TF 2.1.2's builtin FullyConnected (fully_connected_common.cc + esp-nn)
//   only reads scalar filter->params.scale (scales[0]) and applies it to ALL
//   output channels. Models exported by TF 2.19+ (v15_qfriendly) use per-channel
//   INT8 quantization on Dense(128) (128 scales spanning 3.9e-9..2.1e-3) and
//   Dense(3), causing silent 16.4% probability corruption on ESP32-S3 without
//   failing AllocateTensors().
//
// This registration reads TfLiteAffineQuantization::scale per output channel
// and runs exact TFLite reference integer math on the 3 tiny Dense layers
// (~12.8k MACs total, <0.3 ms overhead out of ~295 ms, ~1 KB persistent arena).
#include "tensorflow/lite/c/builtin_op_data.h"
#include "tensorflow/lite/c/common.h"
#include "tensorflow/lite/kernels/internal/common.h"
#include "tensorflow/lite/kernels/internal/quantization_util.h"
#include "tensorflow/lite/kernels/internal/reference/fully_connected.h"
#include "tensorflow/lite/kernels/internal/tensor_ctypes.h"
#include "tensorflow/lite/kernels/kernel_util.h"
#include "tensorflow/lite/micro/kernels/fully_connected.h"
#include "tensorflow/lite/micro/kernels/kernel_util.h"

namespace ai_tflm_fc {

struct OpDataPerChannel {
    int32_t input_zero_point;
    int32_t filter_zero_point;
    int32_t output_zero_point;
    int32_t output_activation_min;
    int32_t output_activation_max;
    int32_t num_channels;
    int32_t *per_channel_mult;
    int32_t *per_channel_shift;
};

static void *Init(TfLiteContext *context, const char * /*buffer*/, size_t /*length*/) {
    return context->AllocatePersistentBuffer(context, sizeof(OpDataPerChannel));
}

static TfLiteStatus Prepare(TfLiteContext *context, TfLiteNode *node) {
    tflite::MicroContext *mc = tflite::GetMicroContext(context);
    auto *data = static_cast<OpDataPerChannel *>(node->user_data);
    const auto *params = static_cast<const TfLiteFullyConnectedParams *>(node->builtin_data);

    TfLiteTensor *input = mc->AllocateTempInputTensor(node, tflite::kFullyConnectedInputTensor);
    TfLiteTensor *filter = mc->AllocateTempInputTensor(node, tflite::kFullyConnectedWeightsTensor);
    TfLiteTensor *bias = mc->AllocateTempInputTensor(node, tflite::kFullyConnectedBiasTensor);
    TfLiteTensor *output = mc->AllocateTempOutputTensor(node, tflite::kFullyConnectedOutputTensor);
    TF_LITE_ENSURE(context, input != nullptr && filter != nullptr && output != nullptr);
    TF_LITE_ENSURE_TYPES_EQ(context, input->type, output->type);
    TF_LITE_ENSURE_TYPES_EQ(context, input->type, filter->type);

    data->num_channels = 0;
    data->per_channel_mult = nullptr;
    data->per_channel_shift = nullptr;

    if (input->type == kTfLiteInt8) {
        const int out_ch = filter->dims->data[filter->dims->size - 2];
        data->num_channels = out_ch;
        data->input_zero_point = input->params.zero_point;
        data->filter_zero_point = filter->params.zero_point;
        data->output_zero_point = output->params.zero_point;

        data->per_channel_mult = static_cast<int32_t *>(
            context->AllocatePersistentBuffer(context, sizeof(int32_t) * (size_t)out_ch));
        data->per_channel_shift = static_cast<int32_t *>(
            context->AllocatePersistentBuffer(context, sizeof(int32_t) * (size_t)out_ch));
        TF_LITE_ENSURE(context, data->per_channel_mult != nullptr && data->per_channel_shift != nullptr);

        const TfLiteAffineQuantization *fq =
            (filter->quantization.type == kTfLiteAffineQuantization)
                ? static_cast<const TfLiteAffineQuantization *>(filter->quantization.params)
                : nullptr;
        const bool is_per_channel = (fq != nullptr && fq->scale != nullptr && fq->scale->size == out_ch);
        const double in_scale = static_cast<double>(input->params.scale);
        const double out_scale = static_cast<double>(output->params.scale);

        for (int c = 0; c < out_ch; c++) {
            double f_scale = is_per_channel ? static_cast<double>(fq->scale->data[c])
                                            : static_cast<double>(filter->params.scale);
            double real_mult = (in_scale * f_scale) / out_scale;
            int shift = 0;
            tflite::QuantizeMultiplier(real_mult, &data->per_channel_mult[c], &shift);
            data->per_channel_shift[c] = static_cast<int32_t>(shift);
        }

        TF_LITE_ENSURE_STATUS(tflite::CalculateActivationRangeQuantized(
            context, params->activation, output,
            &data->output_activation_min, &data->output_activation_max));
    }

    mc->DeallocateTempTfLiteTensor(input);
    mc->DeallocateTempTfLiteTensor(filter);
    if (bias != nullptr) mc->DeallocateTempTfLiteTensor(bias);
    mc->DeallocateTempTfLiteTensor(output);
    return kTfLiteOk;
}

static TfLiteStatus Eval(TfLiteContext *context, TfLiteNode *node) {
    const auto *params = static_cast<const TfLiteFullyConnectedParams *>(node->builtin_data);
    const auto *data = static_cast<const OpDataPerChannel *>(node->user_data);

    const TfLiteEvalTensor *input =
        tflite::micro::GetEvalInput(context, node, tflite::kFullyConnectedInputTensor);
    const TfLiteEvalTensor *filter =
        tflite::micro::GetEvalInput(context, node, tflite::kFullyConnectedWeightsTensor);
    const TfLiteEvalTensor *bias =
        tflite::micro::GetEvalInput(context, node, tflite::kFullyConnectedBiasTensor);
    TfLiteEvalTensor *output =
        tflite::micro::GetEvalOutput(context, node, tflite::kFullyConnectedOutputTensor);

    if (input->type == kTfLiteFloat32) {
        tflite::reference_ops::FullyConnected(
            tflite::FullyConnectedParamsFloat(params->activation),
            tflite::micro::GetTensorShape(input), tflite::micro::GetTensorData<float>(input),
            tflite::micro::GetTensorShape(filter), tflite::micro::GetTensorData<float>(filter),
            tflite::micro::GetTensorShape(bias), tflite::micro::GetTensorData<float>(bias),
            tflite::micro::GetTensorShape(output), tflite::micro::GetTensorData<float>(output));
        return kTfLiteOk;
    }

    if (input->type == kTfLiteInt8) {
        const tflite::RuntimeShape filter_shape = tflite::micro::GetTensorShape(filter);
        const tflite::RuntimeShape output_shape = tflite::micro::GetTensorShape(output);
        const int batches = output_shape.Dims(0);
        const int out_depth = output_shape.Dims(output_shape.DimensionsCount() - 1);
        const int accum_depth = filter_shape.Dims(filter_shape.DimensionsCount() - 1);

        const int8_t *in_data = tflite::micro::GetTensorData<int8_t>(input);
        const int8_t *w_data = tflite::micro::GetTensorData<int8_t>(filter);
        const int32_t *b_data = bias ? tflite::micro::GetTensorData<int32_t>(bias) : nullptr;
        int8_t *out_data = tflite::micro::GetTensorData<int8_t>(output);

        const int32_t in_offset = -data->input_zero_point;
        const int32_t f_offset = -data->filter_zero_point;
        const int32_t out_offset = data->output_zero_point;
        const int32_t act_min = data->output_activation_min;
        const int32_t act_max = data->output_activation_max;

        for (int b = 0; b < batches; b++) {
            const int8_t *in_row = in_data + b * accum_depth;
            int8_t *out_row = out_data + b * out_depth;
            for (int oc = 0; oc < out_depth; oc++) {
                const int8_t *w_row = w_data + oc * accum_depth;
                int32_t acc = b_data ? b_data[oc] : 0;
                for (int d = 0; d < accum_depth; d++) {
                    acc += (static_cast<int32_t>(in_row[d]) + in_offset) *
                           (static_cast<int32_t>(w_row[d]) + f_offset);
                }
                acc = tflite::MultiplyByQuantizedMultiplier(
                    acc, data->per_channel_mult[oc], data->per_channel_shift[oc]);
                acc += out_offset;
                if (acc < act_min) acc = act_min;
                if (acc > act_max) acc = act_max;
                out_row[oc] = static_cast<int8_t>(acc);
            }
        }
        return kTfLiteOk;
    }

    return kTfLiteError;
}

}  // namespace ai_tflm_fc

static inline TFLMRegistration ai_tflm_register_fc_per_channel(void) {
    return tflite::micro::RegisterOp(ai_tflm_fc::Init, ai_tflm_fc::Prepare, ai_tflm_fc::Eval);
}

#endif  // AI_FC_PER_CHANNEL_H
