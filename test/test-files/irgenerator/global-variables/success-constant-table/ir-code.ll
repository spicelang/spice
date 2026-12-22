; ModuleID = 'source.spice'
source_filename = "source.spice"

@SQUARES = internal constant [256 x i32] [i32 0, i32 1, i32 4, i32 9, i32 16, i32 25, i32 36, i32 49, i32 64, i32 81, i32 100, i32 121, i32 144, i32 169, i32 196, i32 225, i32 256, i32 289, i32 324, i32 361, i32 400, i32 441, i32 484, i32 529, i32 576, i32 625, i32 676, i32 729, i32 784, i32 841, i32 900, i32 961, i32 1024, i32 1089, i32 1156, i32 1225, i32 1296, i32 1369, i32 1444, i32 1521, i32 1600, i32 1681, i32 1764, i32 1849, i32 1936, i32 2025, i32 2116, i32 2209, i32 2304, i32 2401, i32 2500, i32 2601, i32 2704, i32 2809, i32 2916, i32 3025, i32 3136, i32 3249, i32 3364, i32 3481, i32 3600, i32 3721, i32 3844, i32 3969, i32 4096, i32 4225, i32 4356, i32 4489, i32 4624, i32 4761, i32 4900, i32 5041, i32 5184, i32 5329, i32 5476, i32 5625, i32 5776, i32 5929, i32 6084, i32 6241, i32 6400, i32 6561, i32 6724, i32 6889, i32 7056, i32 7225, i32 7396, i32 7569, i32 7744, i32 7921, i32 8100, i32 8281, i32 8464, i32 8649, i32 8836, i32 9025, i32 9216, i32 9409, i32 9604, i32 9801, i32 10000, i32 10201, i32 10404, i32 10609, i32 10816, i32 11025, i32 11236, i32 11449, i32 11664, i32 11881, i32 12100, i32 12321, i32 12544, i32 12769, i32 12996, i32 13225, i32 13456, i32 13689, i32 13924, i32 14161, i32 14400, i32 14641, i32 14884, i32 15129, i32 15376, i32 15625, i32 15876, i32 16129, i32 16384, i32 16641, i32 16900, i32 17161, i32 17424, i32 17689, i32 17956, i32 18225, i32 18496, i32 18769, i32 19044, i32 19321, i32 19600, i32 19881, i32 20164, i32 20449, i32 20736, i32 21025, i32 21316, i32 21609, i32 21904, i32 22201, i32 22500, i32 22801, i32 23104, i32 23409, i32 23716, i32 24025, i32 24336, i32 24649, i32 24964, i32 25281, i32 25600, i32 25921, i32 26244, i32 26569, i32 26896, i32 27225, i32 27556, i32 27889, i32 28224, i32 28561, i32 28900, i32 29241, i32 29584, i32 29929, i32 30276, i32 30625, i32 30976, i32 31329, i32 31684, i32 32041, i32 32400, i32 32761, i32 33124, i32 33489, i32 33856, i32 34225, i32 34596, i32 34969, i32 35344, i32 35721, i32 36100, i32 36481, i32 36864, i32 37249, i32 37636, i32 38025, i32 38416, i32 38809, i32 39204, i32 39601, i32 40000, i32 40401, i32 40804, i32 41209, i32 41616, i32 42025, i32 42436, i32 42849, i32 43264, i32 43681, i32 44100, i32 44521, i32 44944, i32 45369, i32 45796, i32 46225, i32 46656, i32 47089, i32 47524, i32 47961, i32 48400, i32 48841, i32 49284, i32 49729, i32 50176, i32 50625, i32 51076, i32 51529, i32 51984, i32 52441, i32 52900, i32 53361, i32 53824, i32 54289, i32 54756, i32 55225, i32 55696, i32 56169, i32 56644, i32 57121, i32 57600, i32 58081, i32 58564, i32 59049, i32 59536, i32 60025, i32 60516, i32 61009, i32 61504, i32 62001, i32 62500, i32 63001, i32 63504, i32 64009, i32 64516, i32 65025]
@printf.str.0 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z11makeSquaresv(ptr dead_on_unwind noalias writable sret([256 x i32]) align 4 %0) #0 {
  %table = alloca [256 x i32], align 4
  %i = alloca i32, align 4
  call void @llvm.memset.p0.i64(ptr align 4 %table, i8 0, i64 1024, i1 false)
  store i32 0, ptr %i, align 4
  br label %for.head.L3

for.head.L3:                                      ; preds = %for.tail.L3, %1
  %2 = load i32, ptr %i, align 4
  %3 = icmp slt i32 %2, 256
  br i1 %3, label %for.body.L3, label %for.exit.L3

for.body.L3:                                      ; preds = %for.head.L3
  %4 = load i32, ptr %i, align 4
  %5 = getelementptr inbounds [256 x i32], ptr %table, i64 0, i32 %4
  %6 = load i32, ptr %i, align 4
  %7 = load i32, ptr %i, align 4
  %8 = mul i32 %7, %6
  store i32 %8, ptr %5, align 4
  br label %for.tail.L3

for.tail.L3:                                      ; preds = %for.body.L3
  %9 = load i32, ptr %i, align 4
  %10 = add i32 %9, 1
  store i32 %10, ptr %i, align 4
  br label %for.head.L3

for.exit.L3:                                      ; preds = %for.head.L3
  %11 = load [256 x i32], ptr %table, align 4
  store [256 x i32] %11, ptr %0, align 4
  ret void
}

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: write)
declare void @llvm.memset.p0.i64(ptr writeonly captures(none), i8, i64, i1 immarg) #1

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define noundef i32 @main() #2 {
  %1 = load i32, ptr getelementptr inbounds ([256 x i32], ptr @SQUARES, i64 0, i32 255), align 4
  %2 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %1)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #3

attributes #0 = { noinline nounwind optnone uwtable }
attributes #1 = { nocallback nofree nosync nounwind willreturn memory(argmem: write) }
attributes #2 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #3 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
