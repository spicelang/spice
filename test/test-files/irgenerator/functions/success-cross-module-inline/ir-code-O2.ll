; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Hidden = type { %interface.Speaker, i32 }
%interface.Speaker = type { ptr }

@printf.str.5 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4

; Function Attrs: noinline norecurse nounwind uwtable
define dso_local noundef i32 @main() local_unnamed_addr #0 {
  %h.i = alloca %struct.Hidden, align 8
  %1 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.5, i32 noundef 42)
  %2 = tail call noundef i32 @_Z6scaledi(i32 noundef 2) #3
  %3 = add i32 %2, 1
  %4 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.5, i32 noundef %3)
  %5 = tail call noundef i32 @_Z10viaPrivatei(i32 noundef 5) #3
  %6 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.5, i32 noundef %5)
  %7 = tail call noundef i32 @_Z15viaPrivateArrayv() #3
  %8 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.5, i32 noundef %7)
  call void @llvm.lifetime.start.p0(ptr nonnull %h.i)
  call void @_ZN6Hidden4ctorEv(ptr noundef nonnull align 8 dereferenceable(16) %h.i) #3
  call void @llvm.lifetime.end.p0(ptr nonnull %h.i)
  %9 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.5, i32 noundef 4)
  %10 = call noundef i32 @_Z21viaPrivateVtableArrayv() #3
  %11 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.5, i32 noundef %10)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

declare i32 @_Z10viaPrivatei(i32) local_unnamed_addr

declare i32 @_Z15viaPrivateArrayv() local_unnamed_addr

declare i32 @_Z21viaPrivateVtableArrayv() local_unnamed_addr

declare i32 @_Z6scaledi(i32) local_unnamed_addr

declare void @_ZN6Hidden4ctorEv(ptr noundef nonnull align 8 dereferenceable(16)) local_unnamed_addr

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.start.p0(ptr captures(none)) #2

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.end.p0(ptr captures(none)) #2

attributes #0 = { noinline norecurse nounwind uwtable }
attributes #1 = { nofree nounwind }
attributes #2 = { nocallback nofree nosync nounwind willreturn memory(argmem: readwrite) }
attributes #3 = { nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
