; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Error = type { i32, ptr }

@anon.string.0 = private unnamed_addr constant [117 x i8] c"Program panicked at ./source.spice:2:5: %s\0A2  panic(Error(\22This is an error\22));\0A   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\0A\00", align 4
@anon.string.1 = private unnamed_addr constant [17 x i8] c"This is an error\00", align 4

; Function Attrs: cold norecurse noreturn nounwind uwtable
define internal fastcc void @_Z3foov() unnamed_addr #0 {
  %1 = alloca %struct.Error, align 8
  %2 = tail call ptr @__acrt_iob_func(i32 2)
  call void @_ZN5Error4ctorEPKc(ptr noundef nonnull align 8 dereferenceable(16) %1, ptr noundef nonnull @anon.string.1) #1
  %3 = getelementptr inbounds nuw i8, ptr %1, i64 8
  %4 = load ptr, ptr %3, align 8
  %5 = call i32 (ptr, ptr, ...) @fprintf(ptr %2, ptr nonnull @anon.string.0, ptr %4)
  call void @_Z13sErrTraceDumpv() #1
  call void @exit(i32 1)
  unreachable
}

; Function Attrs: nounwind
declare dso_local noundef ptr @__acrt_iob_func(i32 noundef) local_unnamed_addr #1

declare void @_ZN5Error4ctorEPKc(ptr, ptr) local_unnamed_addr

; Function Attrs: nofree nounwind
declare noundef i32 @fprintf(ptr noundef captures(none), ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: cold
declare void @_Z13sErrTraceDumpv() local_unnamed_addr #3

; Function Attrs: cold nofree noreturn nounwind
declare void @exit(i32) local_unnamed_addr #4

; Function Attrs: cold mustprogress noinline norecurse noreturn nounwind uwtable
define dso_local noundef i32 @main() local_unnamed_addr #5 {
  tail call fastcc void @_Z3foov()
  unreachable
}

attributes #0 = { cold norecurse noreturn nounwind uwtable }
attributes #1 = { nounwind }
attributes #2 = { nofree nounwind }
attributes #3 = { cold }
attributes #4 = { cold nofree noreturn nounwind }
attributes #5 = { cold mustprogress noinline norecurse noreturn nounwind uwtable }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
