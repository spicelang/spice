; ModuleID = 'source.spice'
source_filename = "source.spice"

@printf.str.0 = private unnamed_addr constant [3 x i8] c"%d\00", align 4, !dbg !0
@llvm.used = appending global [1 x ptr] [ptr @msan.module_ctor], section "llvm.metadata"
@llvm.global_ctors = appending global [1 x { i32, ptr, ptr }] [{ i32, ptr, ptr } { i32 0, ptr @msan.module_ctor, ptr null }]
@__msan_retval_tls = external thread_local(initialexec) global [100 x i64]
@__msan_retval_origin_tls = external thread_local(initialexec) global i32
@__msan_param_tls = external thread_local(initialexec) global [100 x i64]
@__msan_param_origin_tls = external thread_local(initialexec) global [200 x i32]
@__msan_va_arg_tls = external thread_local(initialexec) global [100 x i64]
@__msan_va_arg_origin_tls = external thread_local(initialexec) global [200 x i32]
@__msan_va_arg_overflow_size_tls = external thread_local(initialexec) global i64

; Function Attrs: mustprogress noinline norecurse nounwind optnone sanitize_memory uwtable
define noundef i32 @main() #0 !dbg !16 {
  call void @llvm.donothing()
  %i = alloca i32, align 4
  call void @llvm.lifetime.start.p0(ptr %i), !dbg !22
    #dbg_declare(ptr %i, !21, !DIExpression(), !22)
  %1 = ptrtoint ptr %i to i64, !dbg !22
  %2 = xor i64 %1, 87960930222080, !dbg !22
  %3 = inttoptr i64 %2 to ptr, !dbg !22
  call void @llvm.memset.p0.i64(ptr align 4 %3, i8 -1, i64 4, i1 false), !dbg !22
  %4 = ptrtoint ptr %i to i64, !dbg !22
  %5 = xor i64 %4, 87960930222080, !dbg !22
  %6 = inttoptr i64 %5 to ptr, !dbg !22
  store i32 0, ptr %6, align 4, !dbg !22
  store i32 0, ptr %i, align 4, !dbg !22
  %7 = load i32, ptr %i, align 4, !dbg !23
  %8 = ptrtoint ptr %i to i64, !dbg !23
  %9 = xor i64 %8, 87960930222080, !dbg !23
  %10 = inttoptr i64 %9 to ptr, !dbg !23
  %_msld = load i32, ptr %10, align 4, !dbg !23
  %_msprop = or i32 %_msld, 0, !dbg !23
  %11 = add i32 %7, 1, !dbg !23
  %12 = ptrtoint ptr %i to i64, !dbg !23
  %13 = xor i64 %12, 87960930222080, !dbg !23
  %14 = inttoptr i64 %13 to ptr, !dbg !23
  store i32 %_msprop, ptr %14, align 4, !dbg !23
  store i32 %11, ptr %i, align 4, !dbg !23
  %15 = load i32, ptr %i, align 4, !dbg !24
  %16 = ptrtoint ptr %i to i64, !dbg !24
  %17 = xor i64 %16, 87960930222080, !dbg !24
  %18 = inttoptr i64 %17 to ptr, !dbg !24
  %_msld1 = load i32, ptr %18, align 4, !dbg !24
  store i32 %_msld1, ptr getelementptr (i8, ptr @__msan_va_arg_tls, i64 8), align 8, !dbg !24
  store i64 0, ptr @__msan_va_arg_overflow_size_tls, align 8, !dbg !24
  %_mscmp = icmp ne i32 %_msld1, 0, !dbg !24
  br i1 %_mscmp, label %19, label %20, !dbg !24, !prof !25

19:                                               ; preds = %0
  call void @__msan_warning_noreturn() #6, !dbg !24
  unreachable, !dbg !24

20:                                               ; preds = %0
  %21 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %15), !dbg !24
  call void @llvm.lifetime.end.p0(ptr %i), !dbg !26
  ret i32 0, !dbg !26
}

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.start.p0(ptr captures(none)) #1

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.end.p0(ptr captures(none)) #1

declare void @__msan_init()

; Function Attrs: nounwind uwtable
define internal void @msan.module_ctor() #3 {
  call void @__msan_init()
  ret void
}

declare i32 @__msan_chain_origin(i32)

declare void @__msan_set_origin(ptr, i64, i32)

declare ptr @__msan_memmove(ptr, ptr, i64)

declare ptr @__msan_memcpy(ptr, ptr, i64)

declare ptr @__msan_memset(ptr, i32, i64)

declare void @__msan_instrument_asm_store(ptr, i64)

declare void @__msan_warning_noreturn()

declare void @__msan_maybe_warning_1(i8, i32)

declare void @__msan_maybe_warning_N(ptr, i64, i32)

declare void @__msan_maybe_store_origin_1(i8, ptr, i32)

declare void @__msan_maybe_warning_2(i16, i32)

declare void @__msan_maybe_store_origin_2(i16, ptr, i32)

declare void @__msan_maybe_warning_4(i32, i32)

declare void @__msan_maybe_store_origin_4(i32, ptr, i32)

declare void @__msan_maybe_warning_8(i64, i32)

declare void @__msan_maybe_store_origin_8(i64, ptr, i32)

declare void @__msan_set_alloca_origin_with_descr(ptr, i64, ptr, ptr)

declare void @__msan_set_alloca_origin_no_descr(ptr, i64, ptr)

declare void @__msan_poison_stack(ptr, i64)

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(none)
declare void @llvm.donothing() #4

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: write)
declare void @llvm.memset.p0.i64(ptr writeonly captures(none), i8, i64, i1 immarg) #5

attributes #0 = { mustprogress noinline norecurse nounwind optnone sanitize_memory uwtable }
attributes #1 = { nocallback nofree nosync nounwind willreturn memory(argmem: readwrite) }
attributes #2 = { nofree nounwind }
attributes #3 = { nounwind uwtable }
attributes #4 = { nocallback nofree nosync nounwind willreturn memory(none) }
attributes #5 = { nocallback nofree nosync nounwind willreturn memory(argmem: write) }
attributes #6 = { nomerge }

!llvm.module.flags = !{!8, !9, !10, !11, !12, !13, !14}
!llvm.ident = !{!15}
!llvm.dbg.cu = !{!2}

!0 = !DIGlobalVariableExpression(var: !1, expr: !DIExpression())
!1 = distinct !DIGlobalVariable(name: "printf.str.0", linkageName: "printf.str.0", scope: !2, file: !3, line: 6, type: !5, isLocal: true, isDefinition: true)
!2 = distinct !DICompileUnit(language: DW_LANG_C_plus_plus_14, file: !3, producer: "spice version dev (https://github.com/spicelang/spice)", isOptimized: false, runtimeVersion: 0, emissionKind: FullDebug, globals: !4, splitDebugInlining: false)
!3 = !DIFile(filename: "source.spice", directory: "./test-files/irgenerator/instrumentation/success-msan-and-dbg-info")
!4 = !{!0}
!5 = !DICompositeType(tag: DW_TAG_array_type, baseType: !6, size: 24, elements: !7)
!6 = !DIBasicType(name: "char", size: 8, encoding: DW_ATE_unsigned_char)
!7 = !{}
!8 = !{i32 8, !"PIC Level", i32 2}
!9 = !{i32 7, !"PIE Level", i32 2}
!10 = !{i32 7, !"uwtable", i32 2}
!11 = !{i32 7, !"frame-pointer", i32 0}
!12 = !{i32 7, !"Dwarf Version", i32 5}
!13 = !{i32 2, !"Debug Info Version", i32 3}
!14 = !{i32 4, !"nosanitize_memory", i32 1}
!15 = !{!"spice version dev (https://github.com/spicelang/spice)"}
!16 = distinct !DISubprogram(name: "main", linkageName: "_Z4mainv", scope: !3, file: !3, line: 3, type: !17, scopeLine: 3, flags: DIFlagPrototyped, spFlags: DISPFlagDefinition, unit: !2, retainedNodes: !20)
!17 = !DISubroutineType(types: !18)
!18 = !{!19}
!19 = !DIBasicType(name: "int", size: 32, encoding: DW_ATE_signed)
!20 = !{!21}
!21 = !DILocalVariable(name: "i", scope: !16, file: !3, line: 4, type: !19)
!22 = !DILocation(line: 4, column: 5, scope: !16)
!23 = !DILocation(line: 5, column: 5, scope: !16)
!24 = !DILocation(line: 6, column: 18, scope: !16)
!25 = !{!"branch_weights", i32 1, i32 1048575}
!26 = !DILocation(line: 7, column: 1, scope: !16)
