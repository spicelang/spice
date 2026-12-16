; ModuleID = 'source.spice'
source_filename = "source.spice"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i8:8:32-i16:16:32-i64:64-i128:128-n32:64-S128-Fn32"
target triple = "aarch64-unknown-linux-gnu"

%struct.Vector = type { %interface.IIterable, ptr, i64, i64 }
%interface.IIterable = type { ptr }
%struct.String = type { ptr, i64, i64 }
%struct.VectorIterator = type { %interface.IIterator, ptr, i64 }
%interface.IIterator = type { ptr }

@anon.string.0 = private unnamed_addr constant [7 x i8] c"Hello \00", align 4
@anon.string.1 = private unnamed_addr constant [7 x i8] c"World!\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %stringVec = alloca %struct.Vector, align 8
  %1 = alloca %struct.String, align 8
  %2 = alloca %struct.String, align 8
  %3 = alloca %struct.VectorIterator, align 8
  %str = alloca ptr, align 8
  %4 = alloca ptr, align 8
  %arg.copy = alloca %struct.String, align 8
  call void @_ZN6VectorI6StringE4ctorEv(ptr noundef nonnull align 8 dereferenceable(32) %stringVec)
  call void @_ZN6String4ctorEPKc(ptr noundef nonnull align 8 dereferenceable(24) %1, ptr noundef @anon.string.0)
  call void @_ZN6VectorI6StringE8pushBackERK6String(ptr noundef nonnull align 8 dereferenceable(32) %stringVec, ptr noundef nonnull align 8 dereferenceable(24) %1)
  call void @_ZN6String4ctorEPKc(ptr noundef nonnull align 8 dereferenceable(24) %2, ptr noundef @anon.string.1)
  call void @_ZN6VectorI6StringE8pushBackERK6String(ptr noundef nonnull align 8 dereferenceable(32) %stringVec, ptr noundef nonnull align 8 dereferenceable(24) %2)
  call void @_ZN6VectorI6StringE11getIteratorEv(ptr dead_on_unwind writable sret(%struct.VectorIterator) align 8 %3, ptr noundef nonnull align 8 dereferenceable(32) %stringVec)
  br label %foreach.head.L10

foreach.head.L10:                                 ; preds = %foreach.tail.L10, %0
  %5 = call noundef zeroext i1 @_ZN14VectorIteratorI6StringE7isValidEv(ptr noundef nonnull align 8 dereferenceable(24) %3)
  br i1 %5, label %foreach.body.L10, label %foreach.exit.L10

foreach.body.L10:                                 ; preds = %foreach.head.L10
  %6 = call noundef nonnull ptr @_ZN14VectorIteratorI6StringE3getEv(ptr noundef nonnull align 8 dereferenceable(24) %3)
  store ptr %6, ptr %4, align 8
  %7 = load ptr, ptr %4, align 8
  call void @_ZN6String4ctorERK6String(ptr noundef nonnull align 8 dereferenceable(24) %arg.copy, ptr %7)
  %8 = load %struct.String, ptr %arg.copy, align 8
  call void @_Z5printI6StringEv6String(%struct.String noundef %8)
  br label %foreach.tail.L10

foreach.tail.L10:                                 ; preds = %foreach.body.L10
  call void @_ZN14VectorIteratorI6StringE4nextEv(ptr noundef nonnull align 8 dereferenceable(24) %3)
  br label %foreach.head.L10

foreach.exit.L10:                                 ; preds = %foreach.head.L10
  call void @_ZN6String4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %2)
  call void @_ZN6String4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %1)
  call void @_ZN6VectorI6StringE4dtorEv(ptr noundef nonnull align 8 dereferenceable(32) %stringVec)
  ret i32 0
}

declare void @_ZN6VectorI6StringE4ctorEv(ptr noundef nonnull align 8 dereferenceable(32))

declare void @_ZN6String4ctorEPKc(ptr, ptr)

declare void @_ZN6VectorI6StringE8pushBackERK6String(ptr, ptr)

declare void @_ZN6VectorI6StringE11getIteratorEv(ptr dead_on_unwind noalias writable sret(%struct.VectorIterator) align 8, ptr)

declare i1 @_ZN14VectorIteratorI6StringE7isValidEv(ptr)

declare ptr @_ZN14VectorIteratorI6StringE3getEv(ptr)

declare void @_ZN6String4ctorERK6String(ptr noundef nonnull align 8 dereferenceable(24), ptr)

declare void @_Z5printI6StringEv6String(%struct.String)

declare void @_ZN14VectorIteratorI6StringE4nextEv(ptr)

declare void @_ZN6String4dtorEv(ptr noundef nonnull align 8 dereferenceable(24))

declare void @_ZN6VectorI6StringE4dtorEv(ptr noundef nonnull align 8 dereferenceable(32))

attributes #0 = { mustprogress noinline norecurse nounwind optnone uwtable }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
