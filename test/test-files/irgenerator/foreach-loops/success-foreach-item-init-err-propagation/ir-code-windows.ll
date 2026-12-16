; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Owner = type { i32 }
%struct.Result = type { i32, %struct.Error }
%struct.Error = type { i32, ptr }
%struct.ArrayIterator = type { %interface.IIterator, ptr, i64, i64 }
%interface.IIterator = type { ptr }

@printf.str.0 = private unnamed_addr constant [6 x i8] c"dtor\0A\00", align 4
@anon.string.0 = private unnamed_addr constant [5 x i8] c"boom\00", align 4
@errtrace.origin.sig.0 = private unnamed_addr constant [26 x i8] c"f<Result<int>> fallible()\00", align 4
@errtrace.origin.file.0 = private unnamed_addr constant [15 x i8] c"./source.spice\00", align 4
@anon.array.0 = private unnamed_addr constant [2 x i32] [i32 1, i32 2]
@errtrace.hop.sig.0 = private unnamed_addr constant [21 x i8] c"f<Result<int>> run()\00", align 4
@errtrace.hop.file.0 = private unnamed_addr constant [15 x i8] c"./source.spice\00", align 4
@printf.str.1 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@anon.string.1 = private unnamed_addr constant [61 x i8] c"Assertion failed: Condition 'r.isErr()' evaluated to false.\0A\00", align 4

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_ZN5Owner4ctorEi(ptr noundef nonnull align 4 dereferenceable(4) %0, i32 noundef %1) #0 {
  %this = alloca ptr, align 8
  %v = alloca i32, align 4
  store ptr %0, ptr %this, align 8
  store i32 %1, ptr %v, align 4
  %3 = load ptr, ptr %this, align 8
  store i32 0, ptr %3, align 4
  %4 = load ptr, ptr %this, align 8
  %v.addr = getelementptr inbounds %struct.Owner, ptr %4, i64 0, i32 0
  %5 = load i32, ptr %v, align 4
  store i32 %5, ptr %v.addr, align 4
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_ZN5Owner4dtorEv(ptr noundef nonnull align 4 dereferenceable(4) %0) #0 {
  %this = alloca ptr, align 8
  store ptr %0, ptr %this, align 8
  %2 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0)
  ret void
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef i32 @_ZN5Owner7consumeEi(ptr noundef nonnull align 4 dereferenceable(4) %0, i32 noundef %1) #0 {
  %this = alloca ptr, align 8
  %x = alloca i32, align 4
  store ptr %0, ptr %this, align 8
  store i32 %1, ptr %x, align 4
  %3 = load i32, ptr %x, align 4
  ret i32 %3
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z8falliblev(ptr dead_on_unwind noalias writable sret(%struct.Result) align 8 %0) #0 {
  %2 = alloca %struct.Result, align 8
  call void @_Z3errIiE6ResultIiEPKc(ptr dead_on_unwind writable sret(%struct.Result) align 8 %2, ptr noundef @anon.string.0)
  call void @_Z14sErrTraceResetPKcPKcjj(ptr @errtrace.origin.sig.0, ptr @errtrace.origin.file.0, i32 11, i32 36)
  %3 = load %struct.Result, ptr %2, align 8
  store %struct.Result %3, ptr %0, align 8
  ret void
}

declare void @_Z3errIiE6ResultIiEPKc(ptr dead_on_unwind noalias writable sret(%struct.Result) align 8, ptr)

declare void @_Z14sErrTraceResetPKcPKcjj(ptr, ptr, i32, i32)

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z3runv(ptr dead_on_unwind noalias writable sret(%struct.Result) align 8 %0) #0 {
  %numbers = alloca [2 x i32], align 4
  %2 = alloca %struct.ArrayIterator, align 8
  %3 = alloca %struct.Owner, align 8
  %4 = alloca %struct.Result, align 8
  %item = alloca i32, align 4
  %5 = alloca i32, align 4
  %6 = alloca %struct.Result, align 8
  store [2 x i32] [i32 1, i32 2], ptr %numbers, align 4
  call void @_Z7iterateIiE13ArrayIteratorIiEPim(ptr dead_on_unwind writable sret(%struct.ArrayIterator) align 8 %2, ptr noundef %numbers, i64 noundef 2)
  br label %foreach.head.L15

foreach.head.L15:                                 ; preds = %foreach.tail.L15, %1
  %7 = call noundef zeroext i1 @_ZN13ArrayIteratorIiE7isValidEv(ptr noundef nonnull align 8 dereferenceable(32) %2)
  br i1 %7, label %foreach.body.L15, label %foreach.exit.L15

foreach.body.L15:                                 ; preds = %foreach.head.L15
  call void @_ZN5Owner4ctorEi(ptr noundef nonnull align 4 dereferenceable(4) %3, i32 noundef 3)
  call void @_Z8falliblev(ptr dead_on_unwind writable sret(%struct.Result) align 8 %4)
  %8 = call i1 @_ZN6ResultIiE5isErrEv(ptr %4)
  br i1 %8, label %err.prop.then.L15, label %err.prop.exit.L15, !prof !5

err.prop.then.L15:                                ; preds = %foreach.body.L15
  %9 = call ptr @_ZN6ResultIiE6getErrEv(ptr %4)
  call void @_Z3errIiE6ResultIiERK5Error(ptr dead_on_unwind writable sret(%struct.Result) align 8 %0, ptr %9)
  call void @_Z13sErrTracePushPKcPKcjj(ptr @errtrace.hop.sig.0, ptr @errtrace.hop.file.0, i32 15, i32 41)
  call void @_ZN6ResultIiE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %4)
  call void @_ZN5Owner4dtorEv(ptr noundef nonnull align 4 dereferenceable(4) %3)
  ret void

err.prop.exit.L15:                                ; preds = %foreach.body.L15
  %10 = call ptr @_ZN6ResultIiE6unwrapEv(ptr %4)
  %11 = load i32, ptr %10, align 4
  %12 = call noundef i32 @_ZN5Owner7consumeEi(ptr noundef nonnull align 4 dereferenceable(4) %3, i32 noundef %11)
  store i32 %12, ptr %item, align 4
  %13 = call noundef nonnull ptr @_ZN13ArrayIteratorIiE3getEv(ptr noundef nonnull align 8 dereferenceable(32) %2)
  %14 = load i32, ptr %13, align 4
  store i32 %14, ptr %item, align 4
  %15 = load i32, ptr %item, align 4
  %16 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %15)
  call void @_ZN6ResultIiE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %4)
  call void @_ZN5Owner4dtorEv(ptr noundef nonnull align 4 dereferenceable(4) %3)
  br label %foreach.tail.L15

foreach.tail.L15:                                 ; preds = %err.prop.exit.L15
  call void @_ZN13ArrayIteratorIiE4nextEv(ptr noundef nonnull align 8 dereferenceable(32) %2)
  br label %foreach.head.L15

foreach.exit.L15:                                 ; preds = %foreach.head.L15
  store i32 0, ptr %5, align 4
  call void @_Z2okIiE6ResultIiERKi(ptr dead_on_unwind writable sret(%struct.Result) align 8 %6, ptr noundef nonnull align 4 dereferenceable(4) %5)
  %17 = load %struct.Result, ptr %6, align 8
  store %struct.Result %17, ptr %0, align 8
  ret void
}

declare void @_Z7iterateIiE13ArrayIteratorIiEPim(ptr dead_on_unwind noalias writable sret(%struct.ArrayIterator) align 8, ptr, i64)

declare i1 @_ZN13ArrayIteratorIiE7isValidEv(ptr)

declare i1 @_ZN6ResultIiE5isErrEv(ptr)

declare ptr @_ZN6ResultIiE6getErrEv(ptr)

declare void @_Z3errIiE6ResultIiERK5Error(ptr dead_on_unwind noalias writable sret(%struct.Result) align 8, ptr)

declare void @_Z13sErrTracePushPKcPKcjj(ptr, ptr, i32, i32)

declare void @_ZN6ResultIiE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24))

declare ptr @_ZN6ResultIiE6unwrapEv(ptr)

declare ptr @_ZN13ArrayIteratorIiE3getEv(ptr)

declare void @_ZN13ArrayIteratorIiE4nextEv(ptr)

declare void @_Z2okIiE6ResultIiERKi(ptr dead_on_unwind noalias writable sret(%struct.Result) align 8, ptr)

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define noundef i32 @main() #2 {
  %r = alloca %struct.Result, align 8
  call void @_Z3runv(ptr dead_on_unwind writable sret(%struct.Result) align 8 %r)
  %1 = call noundef zeroext i1 @_ZN6ResultIiE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %r)
  br i1 %1, label %assert.exit.L23, label %assert.then.L23, !prof !6

assert.then.L23:                                  ; preds = %0
  %2 = call ptr @__acrt_iob_func(i32 2)
  %3 = call i32 (ptr, ptr, ...) @fprintf(ptr %2, ptr @anon.string.1)
  call void @exit(i32 1)
  unreachable

assert.exit.L23:                                  ; preds = %0
  call void @_ZN6ResultIiE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %r)
  ret i32 0
}

; Function Attrs: nofree
declare noundef i32 @fprintf(ptr noundef captures(none), ptr noundef readonly captures(none), ...) local_unnamed_addr #3

; Function Attrs: nounwind
declare noundef ptr @__acrt_iob_func(i32 noundef) #4

; Function Attrs: cold noreturn nounwind
declare void @exit(i32) #5

attributes #0 = { noinline nounwind optnone uwtable }
attributes #1 = { nofree nounwind }
attributes #2 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #3 = { nofree }
attributes #4 = { nounwind }
attributes #5 = { cold noreturn nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
!5 = !{!"branch_weights", i32 1, i32 1048575}
!6 = !{!"branch_weights", i32 1048575, i32 1}
