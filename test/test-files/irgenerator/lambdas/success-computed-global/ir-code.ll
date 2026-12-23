; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Ops = type { { ptr, ptr, i64 }, { ptr, ptr, i64 } }

@OPS = internal constant %struct.Ops { { ptr, ptr, i64 } { ptr @OPS.lambda0, ptr null, i64 0 }, { ptr, ptr, i64 } { ptr @OPS.lambda0, ptr null, i64 0 } }
@OFFSETS = internal constant [2 x i32] [i32 10, i32 20]
@anon.array.0 = private unnamed_addr constant [2 x i32] [i32 10, i32 20]
@printf.str.0 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4

; Function Attrs: noinline nounwind optnone uwtable
define internal i32 @OPS.lambda0(i32 %0, ptr %1) #0 {
  %x = alloca i32, align 4
  %captures = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %nested = alloca { ptr, ptr, i64 }, align 8
  store i32 %0, ptr %x, align 4
  store ptr %1, ptr %captures, align 8
  store ptr @_Z15lambda.L12C21.0i.OPS.lambda0, ptr %fat.ptr, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr null, ptr %3, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %4, align 8
  %5 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %5, ptr %nested, align 8
  %6 = load i32, ptr %x, align 4
  %7 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %nested, i32 0, i32 1
  %captures1 = load ptr, ptr %7, align 8
  %fct = load ptr, ptr %nested, align 8
  %8 = call i32 %fct(i32 %6, ptr %captures1)
  %9 = load i32, ptr getelementptr inbounds ([2 x i32], ptr @OFFSETS, i64 0, i32 1), align 4
  %10 = add i32 %8, %9
  ret i32 %10
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i32 @_Z15lambda.L12C21.0i.OPS.lambda0(i32 %0, ptr %1) #0 {
  %y = alloca i32, align 4
  %captures = alloca ptr, align 8
  store i32 %0, ptr %y, align 4
  store ptr %1, ptr %captures, align 8
  %3 = load i32, ptr %y, align 4
  %4 = add i32 %3, 1
  ret i32 %4
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z7makeOpsv(ptr dead_on_unwind noalias writable sret(%struct.Ops) align 8 %0) #0 {
  %ops = alloca %struct.Ops, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  store %struct.Ops zeroinitializer, ptr %ops, align 8
  %first.addr = getelementptr inbounds %struct.Ops, ptr %ops, i64 0, i32 0
  store ptr @_Z15lambda.L11C17.0i, ptr %fat.ptr, align 8
  %2 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr null, ptr %2, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %3, align 8
  %4 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %4, ptr %first.addr, align 8
  %second.addr = getelementptr inbounds %struct.Ops, ptr %ops, i64 0, i32 1
  %first.addr1 = getelementptr inbounds %struct.Ops, ptr %ops, i64 0, i32 0
  %5 = load { ptr, ptr, i64 }, ptr %first.addr1, align 8
  store { ptr, ptr, i64 } %5, ptr %second.addr, align 8
  %6 = load %struct.Ops, ptr %ops, align 8
  store %struct.Ops %6, ptr %0, align 8
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i32 @_Z15lambda.L11C17.0i(i32 %0, ptr %1) #0 {
  %x = alloca i32, align 4
  %captures = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %nested = alloca { ptr, ptr, i64 }, align 8
  store i32 %0, ptr %x, align 4
  store ptr %1, ptr %captures, align 8
  store ptr @_Z15lambda.L12C21.0i, ptr %fat.ptr, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr null, ptr %3, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %4, align 8
  %5 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %5, ptr %nested, align 8
  %6 = load i32, ptr %x, align 4
  %7 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %nested, i32 0, i32 1
  %captures1 = load ptr, ptr %7, align 8
  %fct = load ptr, ptr %nested, align 8
  %8 = call i32 %fct(i32 %6, ptr %captures1)
  %9 = load i32, ptr getelementptr inbounds ([2 x i32], ptr @OFFSETS, i64 0, i32 1), align 4
  %10 = add i32 %8, %9
  ret i32 %10
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i32 @_Z15lambda.L12C21.0i(i32 %0, ptr %1) #0 {
  %y = alloca i32, align 4
  %captures = alloca ptr, align 8
  store i32 %0, ptr %y, align 4
  store ptr %1, ptr %captures, align 8
  %3 = load i32, ptr %y, align 4
  %4 = add i32 %3, 1
  ret i32 %4
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i64 @_Z11makeOffsetsv() #0 {
  %1 = alloca [2 x i32], align 8
  store [2 x i32] [i32 10, i32 20], ptr %1, align 4
  %2 = load i64, ptr %1, align 8
  ret i64 %2
}

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define noundef i32 @main() #1 {
  %second = alloca { ptr, ptr, i64 }, align 8
  %1 = load { ptr, ptr, i64 }, ptr getelementptr inbounds (%struct.Ops, ptr @OPS, i64 0, i32 1), align 8
  store { ptr, ptr, i64 } %1, ptr %second, align 8
  %2 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %second, i32 0, i32 1
  %captures = load ptr, ptr %2, align 8
  %fct = load ptr, ptr %second, align 8
  %3 = call i32 %fct(i32 1, ptr %captures)
  %4 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %3)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

attributes #0 = { noinline nounwind optnone uwtable }
attributes #1 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #2 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
