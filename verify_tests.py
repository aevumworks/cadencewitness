"""Report actual designated test passes separately from successful skips."""
import argparse
import json
import shutil
import subprocess
import unittest

CORE_MODULES=("test_apng_alpha_kit","test_apng_alpha_stage","test_apng_alpha_receipt","test_apng_over_alpha","test_decoded_rgb_kit.RGBKit.test_fixed_read_only","test_decoded_rgb_receipt.DecodedRGB.test_channel_boundary","test_decoded_rgb_receipt.DecodedRGB.test_cli_pin_and_scope","test_subtitle_overlap_kit.SubtitleKit","test_subtitle_overlap_receipt.SubtitleOverlap","test_subtitle_timeline_receipt.TimelineTests","test_streamed_timeline_receipt.StreamedTimelineTests","test_guarded_animation_export","test_animation_option_preflight","test_try_staged_pcm_wav","test_staged_pcm_wav","test_strict_movie_duration.StrictMovieTests.test_aac_priming_packet_and_tail_must_be_corroborated","test_strict_movie_duration.StrictMovieTests.test_exact_exclusive_boundary_and_disagreement","test_bwf_origin_review.BWFOriginTest.test_explicit_source_pin_and_version_scope","test_frame_repeats.RepeatTests","test_ffprobe_timestamps.ParserTests","test_frame_sequence_receipt.FrameSequenceTest.test_inventory_boundaries","test_frame_sequence_receipt.FrameSequenceTest.test_numeric_prefix_suffix_and_canonical_padding","test_hls_vtt_receipt.HLSVTTTests.test_six_cli_controls","test_wav_loop_receipt.LoopTests.test_same_pcm_separate_loop_contract","test_wav_cue_receipt.CueTests.test_same_pcm_separate_marker_contract","test_wav_layout_receipt","test_animation_delivery_receipt.FileDeliveryTests","test_animation_delay_receipt.DelayTests","test_flat_alpha_receipt","test_h264_aspect_layer_receipt.AspectLayerTests.test_pasp_explicit_and_ambiguous","test_h264_aspect_layer_receipt.AspectLayerTests.test_bounded_frame_spans_and_missing_evidence","test_webvtt_header_receipt.HeaderTests.test_literal_blocks_and_refusals","test_timeline_batch_receipt.TimelineBatchTests.test_plan_and_fail_closed","test_clean_aperture_receipt","test_hdr_sei_placement","test_duration_band_receipt","test_hevc_parameter_batch.HEVCBatchTests.test_manifest_and_missing_evidence","test_hevc_parameter_contract.HEVCContractTests.test_pin_and_exact_array_schema","test_hevc_sample_entry_receipt.HEVCParserTests","test_hdr_side_data_contract","test_hdr_side_data_batch.HDRBatchTests.test_pinned_manifest_and_unverified_never_disappears","test_hdr_side_data_receipt.HDRSideDataTests.test_exact_rationals_unknown_and_alignment","test_band","test_input","test_long_gaps","test_schedule_grid",
              "test_sensitivity","test_short_count","test_subtitle_script_replay","test_subtitle_script_receipt.ScriptReceiptTests.test_scoped_identity_not_track_ordinal_or_legacy_language",
              "test_subtitle_script_receipt.ScriptReceiptTests.test_duplicate_contract_member_refuses_before_native_access",
    "test_subtitle_script_batch_receipt.ScriptBatchTests.test_manifest_rejects_duplicate_ids_paths_and_members",
    "test_subtitle_script_batch_receipt.ScriptBatchTests.test_aggregate_never_drops_an_unverified_item",
              "test_trace","test_trace_oracle","test_verify_tests",
              "test_mp4_layout_receipt.MP4LayoutTests.test_bounded_header_inventory",
              "test_keyframe_gap_receipt.KeyframeGapTests.test_exact_bound_tail_and_first_key",
              "test_keyframe_gap_batch.KeyframeGapBatchTests.test_manifest_and_aggregate_fail_closed")
CORE_REQUIRED=(
    "test_apng_alpha_kit.APNGAlphaKit.test_actual_fixed_artifacts",
    "test_apng_alpha_stage.AlphaStageOffline.test_reject_bad_alpha_preserve_existing",
    "test_apng_alpha_stage.AlphaStageOffline.test_bad_pin_and_unsupported_before_decoder",
    "test_apng_alpha_receipt.AlphaReceipt.test_fixture_and_raw_controls",
    "test_apng_alpha_receipt.AlphaReceipt.test_all_filters_and_disposal",
    "test_apng_alpha_receipt.AlphaReceipt.test_cli_readonly",
    "test_apng_alpha_receipt.AlphaReceipt.test_seeded_full_rgba_filter_roundtrips",
    "test_apng_over_alpha.APNGOverAlpha.test_recorded_cases_and_fixture",
    "test_decoded_rgb_kit.RGBKit.test_fixed_read_only",
    "test_decoded_rgb_receipt.DecodedRGB.test_channel_boundary",
    "test_decoded_rgb_receipt.DecodedRGB.test_cli_pin_and_scope",
    "test_subtitle_overlap_kit.SubtitleKit.test_fixed_download",
    "test_subtitle_overlap_receipt.SubtitleOverlap.test_exact_intervals",
    "test_subtitle_overlap_receipt.SubtitleOverlap.test_random_integer_time_oracle",
    "test_subtitle_overlap_receipt.SubtitleOverlap.test_stage_refuses_overwrite",
    "test_subtitle_timeline_receipt.TimelineTests.test_raw_order_and_nonpositive",
    "test_subtitle_timeline_receipt.TimelineTests.test_valid_overlap_is_diagnostic",
    "test_subtitle_timeline_receipt.TimelineTests.test_unsupported",
    "test_streamed_timeline_receipt.StreamedTimelineTests.test_parity",
    "test_streamed_timeline_receipt.StreamedTimelineTests.test_late_invalidity_after_content_mismatch",
    "test_guarded_animation_export.GuardTests.test_short_and_surplus_block_before_capture",
    "test_guarded_animation_export.GuardTests.test_existing_target_untouched",
    "test_animation_option_preflight.Tests.test_scalar_exact_and_cardinality",
    "test_animation_option_preflight.Tests.test_multiple_named_issues",
    "test_try_staged_pcm_wav.TrialTests.test_independent_wav_receipt_for_transaction",
    "test_staged_pcm_wav.StagedWavTests.test_terminal_matrix",
    "test_staged_pcm_wav.StagedWavTests.test_real_task_cancellation_after_pcm",
    "test_staged_pcm_wav.StagedWavTests.test_replace_failure_and_cleanup",
    "test_strict_movie_duration.StrictMovieTests.test_aac_priming_packet_and_tail_must_be_corroborated",
    "test_strict_movie_duration.StrictMovieTests.test_exact_exclusive_boundary_and_disagreement",
    "test_bwf_origin_review.BWFOriginTest.test_explicit_source_pin_and_version_scope",
    "test_schedule_grid.GridTest.test_integer_grid_matches_independent_fraction_oracle",
    "test_schedule_grid.GridTest.test_large_fractional_grid_retains_exact_roster",
    "test_frame_repeats.RepeatTests.test_streamed_receipt_matches_materialized_grid_and_runs",
    "test_ffprobe_timestamps.ParserTests.test_positive_scale_integer_order_and_exact_millisecond_oracle",
    "test_frame_sequence_receipt.FrameSequenceTest.test_inventory_boundaries",
    "test_frame_sequence_receipt.FrameSequenceTest.test_numeric_prefix_suffix_and_canonical_padding",
    "test_hls_vtt_receipt.HLSVTTTests.test_six_cli_controls",
    "test_wav_loop_receipt.LoopTests.test_same_pcm_separate_loop_contract",
    "test_wav_cue_receipt.CueTests.test_same_pcm_separate_marker_contract",
    "test_wav_layout_receipt.WaveLayout.test_exact_samples_different_mask",
    "test_animation_delivery_receipt.FileDeliveryTests.test_policy_distinct_from_exact",
    "test_animation_delivery_receipt.FileDeliveryTests.test_unknown_delay_and_known_pixel_change",
    "test_animation_delay_receipt.DelayTests.test_cumulative_boundary_oracle",
    "test_animation_delay_receipt.DelayTests.test_constrained_minimax_against_all_small_schedules",
    "test_animation_delay_receipt.DelayTests.test_exact_unavailable_and_quantization",
    "test_animation_delay_receipt.DelayTests.test_cli_unchanged_original",
    "test_flat_alpha_receipt.Tests.test_approved_placement_and_color",
    "test_flat_alpha_receipt.Tests.test_invalid_mask_and_plan",
    "test_flat_alpha_receipt.Tests.test_cli_read_only",
    "test_h264_aspect_layer_receipt.AspectLayerTests.test_bounded_frame_spans_and_missing_evidence",
    "test_h264_aspect_layer_receipt.AspectLayerTests.test_pasp_explicit_and_ambiguous",
    "test_webvtt_header_receipt.HeaderTests.test_literal_blocks_and_refusals",
    "test_timeline_batch_receipt.TimelineBatchTests.test_plan_and_fail_closed",
    "test_clean_aperture_receipt.CleanApertureTests.test_exact_rational_and_presence",
    "test_clean_aperture_receipt.CleanApertureTests.test_invalid_and_ambiguous",
    "test_hdr_sei_placement.SEIPlacementTests.test_distinct_selected_messages_and_unrelated_sei",
    "test_hdr_sei_placement.SEIPlacementTests.test_invalid_and_extended_message_header",
    "test_duration_band_receipt.DurationBandTests.test_independent_integer_threshold_oracle",
    "test_duration_band_receipt.DurationBandTests.test_cli_pin_and_position",
    "test_hevc_parameter_batch.HEVCBatchTests.test_manifest_and_missing_evidence",
    "test_hevc_parameter_contract.HEVCContractTests.test_pin_and_exact_array_schema",
    "test_hevc_sample_entry_receipt.HEVCParserTests.test_length_delimited_sample_and_config_headers",
    "test_hdr_side_data_contract.HDRContractTests.test_compact_exact_runs_and_invalid_contracts",
    "test_hdr_side_data_batch.HDRBatchTests.test_pinned_manifest_and_unverified_never_disappears",
    "test_hdr_side_data_receipt.HDRSideDataTests.test_exact_rationals_unknown_and_alignment",
    "test_keyframe_gap_batch.KeyframeGapBatchTests.test_manifest_and_aggregate_fail_closed",
    "test_band.BandTests.test_exhaustive_against_joint_oracle",
    "test_long_gaps.LongGapsTests.test_exhaustive_integer_oracle",
    "test_short_count.MinimumShortTest.test_independent_discrete_oracle",
    "test_trace_oracle.TraceOracleTest.test_exhaustive_small_boxes",
    "test_verify_tests.ReceiptResultTest.test_only_actual_success_is_recorded",
    "test_mp4_layout_receipt.MP4LayoutTests.test_bounded_header_inventory",
    "test_keyframe_gap_receipt.KeyframeGapTests.test_exact_bound_tail_and_first_key",
    "test_subtitle_script_replay.ScriptDeclarationTests.test_explicit_script_labels_and_missing_evidence",
    "test_subtitle_script_receipt.ScriptReceiptTests.test_scoped_identity_not_track_ordinal_or_legacy_language",
    "test_subtitle_script_receipt.ScriptReceiptTests.test_duplicate_contract_member_refuses_before_native_access",
    "test_subtitle_script_batch_receipt.ScriptBatchTests.test_manifest_rejects_duplicate_ids_paths_and_members",
    "test_subtitle_script_batch_receipt.ScriptBatchTests.test_aggregate_never_drops_an_unverified_item",
)
NATIVE_REQUIRED=(
    "test_decoded_rgb_kit.RGBKit.test_native_stage_and_preview",
    "test_decoded_rgb_stage.ColorStage.test_native_restoration",
    "test_decoded_rgb_receipt.DecodedRGB.test_native_sixteen_color_declared_copies",
    "test_streamed_timeline_receipt.StreamedTimelineNativeTests.test_actual_native_parity",
    "test_strict_movie_duration.StrictMovieTests.test_native_aac_priming_and_padded_tail",
    "test_strict_movie_duration.StrictMovieTests.test_native_picture_audio_and_leading_edit",
    "test_bwf_origin_review.BWFOriginTest.test_native_bext_and_same_pcm_remux",
    "test_frame_repeats.RepeatIntegrationTests.test_same_pts_different_decoded_content",
    "test_ffprobe_timestamps.ActualVideoTests.test_reordered_packets_do_not_define_frame_cadence",
    "test_ffprobe_timestamps.ActualVideoTests.test_exact_and_remuxed_and_deliberately_sparse",
    "test_frame_sequence_receipt.FrameSequenceTest.test_actual_numbered_image_input",
    "test_wav_cue_receipt.CueTests.test_native_stream_copy_loses_ordinary_cues",
    "test_wav_loop_receipt.LoopTests.test_native_stream_copy_loses_sample_loops",
    "test_animation_delivery_receipt.NativeFileDeliveryTests.test_native_seven_file_verdicts",
    "test_animation_delivery_receipt.NativeFileDeliveryTests.test_native_constrained_gif_preserves_frames_and_total",
    "test_animation_delay_receipt.NativeDelayTests.test_actual_webp_gif_apng_timing",
    "test_av_source_receipt.AVSourceTests.test_native_source_ownership",
    "test_h264_aspect_layer_receipt.AspectLayerTests.test_actual_midstream_aspect_drift_hidden_by_agreeing_summaries",
    "test_h264_aspect_layer_receipt.AspectLayerTests.test_actual_pasp_and_elementary_sar_disagree_despite_equal_pixels",
    "test_webvtt_header_receipt.HeaderTests.test_native_copy_preserves_cues_but_drops_declarations",
    "test_timeline_batch_receipt.TimelineBatchTests.test_native_slot_identity",
    "test_try_hevc_delivery.HEVCQuickstartTests.test_native_cli_trial",
    "test_hevc_parameter_batch.HEVCBatchTests.test_native_batch_parameter_and_placement_distinction",
    "test_hevc_parameter_contract.HEVCContractTests.test_native_identical_samples_changed_sps_contract",
    "test_hevc_sample_entry_receipt.HEVCNativeTests.test_native_tag_only_relabel_and_parameter_set_filter",
    "test_try_hdr_delivery.HDRQuickstartTests.test_native_cli_demo",
    "test_hdr_side_data_batch.HDRBatchTests.test_native_batch_preserves_known_differences_and_missing_files",
    "test_hdr_side_data_receipt.HDRSideDataTests.test_native_late_mastering_and_content_light_changes",
    "test_keyframe_gap_batch.KeyframeGapBatchTests.test_native_three_deliveries_and_missing_file",
    "test_keyframe_gap_receipt.KeyframeGapTests.test_native_lossless_equal_frames_different_gop",
    "test_display_matrix.DisplayMatrixTests.test_same_reported_angle_hides_reflection",
    "test_subtitle_font_replay.SubtitleFontReplayTest.test_actual_missing_cjk_fallback",
    "test_webvtt_settings_receipt.WebVTTSettingsTests.test_actual_native_cue_side_data_loss",
    "test_apng_playback_receipt.APNGPlaybackTests.test_native_single_play_decoding",
    "test_gif_loop_receipt.GifLoopTests.test_native_gif_same_frames_different_loop_declarations",
    "test_webp_blend_replay.WebPBlendTests.test_native_blend_changes_playback_not_encoded_tiles",
    "test_gif_playback_receipt.GifPlaybackTests.test_native_disposal_changes_following_frame",
    "test_gif_playback_receipt.GifPlaybackTests.test_transparency_projection",
    "test_mp4_layout_receipt.MP4LayoutTests.test_actual_faststart_same_packets_and_frames",
    "test_color_metadata_receipt.ColorMetadataTests.test_remux_chroma_location_changes_declaration_not_native_samples",
    "test_color_metadata_receipt.ColorMetadataTests.test_pixel_format_distinguishes_equal_common_rgb_conversion",
)


class ReceiptResult(unittest.TextTestResult):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.passed=set()

    def addSuccess(self,test):
        self.passed.add(test.id())
        super().addSuccess(test)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native",action="store_true")
    args=p.parse_args()
    if args.native:
        for tool in ("ffmpeg","ffprobe"):
            if not shutil.which(tool):
                p.exit(2,f"required native tool missing: {tool}\n")
            print(subprocess.check_output([tool,"-version"],text=True).splitlines()[0],flush=True)
    loader=unittest.defaultTestLoader
    suite=loader.discover(".") if args.native else loader.loadTestsFromNames(CORE_MODULES)
    result=unittest.TextTestRunner(verbosity=2,resultclass=ReceiptResult).run(suite)
    required=set(CORE_REQUIRED+(NATIVE_REQUIRED if args.native else ()))
    missing=sorted(required-result.passed)
    print(json.dumps({"tests":result.testsRun,"skipped":len(result.skipped),
                      "required_passed":sorted(required & result.passed),
                      "required_not_passed":missing,"suite_success":result.wasSuccessful()}))
    return 0 if result.wasSuccessful() and not missing else 1


if __name__=="__main__":
    raise SystemExit(main())
