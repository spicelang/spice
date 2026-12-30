; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Outer = type { ptr, i64, %struct.Inner }
%struct.Inner = type { ptr, i32 }

@printf.str.0 = private unnamed_addr constant [30 x i8] c"Root inner parent is nil: %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [38 x i8] c"Child inner parent is root inner: %d\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [23 x i8] c"Root parent value: %d\0A\00", align 4
@printf.str.3 = private unnamed_addr constant [24 x i8] c"Child parent value: %d\0A\00", align 4
@printf.str.4 = private unnamed_addr constant [18 x i8] c"Depth of nil: %d\0A\00", align 4
@printf.str.5 = private unnamed_addr constant [19 x i8] c"Depth of root: %d\0A\00", align 4
@printf.str.6 = private unnamed_addr constant [20 x i8] c"Depth of child: %d\0A\00", align 4

; Function Attrs: nofree noinline norecurse nounwind uwtable
define dso_local noundef i32 @main() local_unnamed_addr #0 {
  %root = alloca %struct.Outer, align 8
  %child.sroa.3 = alloca ptr, align 8
  %1 = getelementptr inbounds nuw i8, ptr %root, i64 16
  %.sroa.2.0..sroa_idx.i = getelementptr inbounds nuw i8, ptr %root, i64 24
  call void @llvm.memset.p0.i64(ptr noundef nonnull align 8 dereferenceable(32) %root, i8 0, i64 32, i1 false)
  store i32 1, ptr %.sroa.2.0..sroa_idx.i, align 8
  store ptr %1, ptr %child.sroa.3, align 8
  %2 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.0, i32 noundef 1)
  %3 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.1, i32 noundef 1)
  %4 = load ptr, ptr %root, align 8
  %5 = icmp eq ptr %4, null
  br i1 %5, label %_ZN5Outer14getParentValueEP5Outer.exit12, label %if.exit.L25.i

if.exit.L25.i:                                    ; preds = %0
  %value.addr.i = getelementptr inbounds nuw i8, ptr %4, i64 24
  %6 = load i32, ptr %value.addr.i, align 4
  br label %_ZN5Outer14getParentValueEP5Outer.exit12

_ZN5Outer14getParentValueEP5Outer.exit12:         ; preds = %0, %if.exit.L25.i
  %common.ret.op.i = phi i32 [ %6, %if.exit.L25.i ], [ -1, %0 ]
  %7 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.2, i32 noundef %common.ret.op.i)
  %8 = load i32, ptr %.sroa.2.0..sroa_idx.i, align 8
  %9 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.3, i32 noundef %8)
  %10 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.4, i32 noundef 0)
  br label %while.body.L34.i

while.body.L34.i:                                 ; preds = %_ZN5Outer14getParentValueEP5Outer.exit12, %while.body.L34.i
  %depth.05.i = phi i32 [ %11, %while.body.L34.i ], [ 0, %_ZN5Outer14getParentValueEP5Outer.exit12 ]
  %inner.04.i = phi ptr [ %12, %while.body.L34.i ], [ %1, %_ZN5Outer14getParentValueEP5Outer.exit12 ]
  %11 = add i32 %depth.05.i, 1
  %12 = load ptr, ptr %inner.04.i, align 8
  %.not.i = icmp eq ptr %12, null
  br i1 %.not.i, label %_Z8getDepthPK5Inner.exit, label %while.body.L34.i

_Z8getDepthPK5Inner.exit:                         ; preds = %while.body.L34.i
  %13 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.5, i32 noundef %11)
  br label %while.body.L34.i13

while.body.L34.i13:                               ; preds = %_Z8getDepthPK5Inner.exit, %while.body.L34.i13
  %depth.05.i14 = phi i32 [ %14, %while.body.L34.i13 ], [ 0, %_Z8getDepthPK5Inner.exit ]
  %inner.04.i15 = phi ptr [ %15, %while.body.L34.i13 ], [ %child.sroa.3, %_Z8getDepthPK5Inner.exit ]
  %14 = add i32 %depth.05.i14, 1
  %15 = load ptr, ptr %inner.04.i15, align 8
  %.not.i16 = icmp eq ptr %15, null
  br i1 %.not.i16, label %_Z8getDepthPK5Inner.exit17, label %while.body.L34.i13

_Z8getDepthPK5Inner.exit17:                       ; preds = %while.body.L34.i13
  %16 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.6, i32 noundef %14)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: write)
declare void @llvm.memset.p0.i64(ptr writeonly captures(none), i8, i64, i1 immarg) #2

attributes #0 = { nofree noinline norecurse nounwind uwtable }
attributes #1 = { nofree nounwind }
attributes #2 = { nocallback nofree nosync nounwind willreturn memory(argmem: write) }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
