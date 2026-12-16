; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Counter = type { i64 }

@printf.str.0 = private unnamed_addr constant [20 x i8] c"Counter1 value: %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [20 x i8] c"Counter2 value: %d\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [20 x i8] c"Counter3 value: %d\0A\00", align 4
@printf.str.3 = private unnamed_addr constant [20 x i8] c"Counter4 value: %d\0A\00", align 4
@printf.str.4 = private unnamed_addr constant [20 x i8] c"Counter5 value: %d\0A\00", align 4
@printf.str.5 = private unnamed_addr constant [20 x i8] c"Counter6 value: %d\0A\00", align 4
@printf.str.6 = private unnamed_addr constant [20 x i8] c"Counter7 value: %d\0A\00", align 4
@printf.str.7 = private unnamed_addr constant [20 x i8] c"Counter8 value: %d\0A\00", align 4
@printf.str.8 = private unnamed_addr constant [20 x i8] c"Counter8 value: %d\0A\00", align 4
@printf.str.9 = private unnamed_addr constant [20 x i8] c"Counter8 value: %d\0A\00", align 4
@printf.str.10 = private unnamed_addr constant [20 x i8] c"Counter8 value: %d\0A\00", align 4
@printf.str.11 = private unnamed_addr constant [20 x i8] c"Counter8 value: %d\0A\00", align 4
@anon.string.0 = private unnamed_addr constant [61 x i8] c"Assertion failed: Condition 'res == 14' evaluated to false.\0A\00", align 4
@printf.str.12 = private unnamed_addr constant [20 x i8] c"Counter8 value: %d\0A\00", align 4

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_ZN7Counter4ctorEl(ptr noundef nonnull align 8 dereferenceable(8) %0, i64 noundef %1) #0 {
  %this = alloca ptr, align 8
  %initialValue = alloca i64, align 8
  store ptr %0, ptr %this, align 8
  store i64 %1, ptr %initialValue, align 8
  %3 = load ptr, ptr %this, align 8
  store i64 0, ptr %3, align 8
  %4 = load ptr, ptr %this, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %4, i64 0, i32 0
  %5 = load i64, ptr %initialValue, align 8
  store i64 %5, ptr %value.addr, align 8
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %0) #0 {
  %this = alloca ptr, align 8
  store ptr %0, ptr %this, align 8
  %2 = load ptr, ptr %this, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %2, i64 0, i32 0
  %3 = load i64, ptr %value.addr, align 8
  ret i64 %3
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i64 @_Z7op.plus7Counter7Counter(%struct.Counter noundef %0, %struct.Counter noundef %1) #0 {
  %c1 = alloca %struct.Counter, align 8
  %c2 = alloca %struct.Counter, align 8
  %3 = alloca %struct.Counter, align 8
  %4 = alloca %struct.Counter, align 8
  store %struct.Counter %0, ptr %c1, align 8
  store %struct.Counter %1, ptr %c2, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %c1, i64 0, i32 0
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %c2, i64 0, i32 0
  %5 = load i64, ptr %value.addr1, align 8
  %6 = load i64, ptr %value.addr, align 8
  %7 = add i64 %6, %5
  call void @_ZN7Counter4ctorEl(ptr noundef nonnull align 8 dereferenceable(8) %3, i64 noundef %7)
  %8 = load %struct.Counter, ptr %3, align 8
  store %struct.Counter %8, ptr %4, align 8
  %9 = load i64, ptr %4, align 8
  ret i64 %9
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i64 @_Z8op.minus7Counter7Counter(%struct.Counter noundef %0, %struct.Counter noundef %1) #0 {
  %c1 = alloca %struct.Counter, align 8
  %c2 = alloca %struct.Counter, align 8
  %3 = alloca %struct.Counter, align 8
  %4 = alloca %struct.Counter, align 8
  store %struct.Counter %0, ptr %c1, align 8
  store %struct.Counter %1, ptr %c2, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %c1, i64 0, i32 0
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %c2, i64 0, i32 0
  %5 = load i64, ptr %value.addr1, align 8
  %6 = load i64, ptr %value.addr, align 8
  %7 = sub i64 %6, %5
  call void @_ZN7Counter4ctorEl(ptr noundef nonnull align 8 dereferenceable(8) %3, i64 noundef %7)
  %8 = load %struct.Counter, ptr %3, align 8
  store %struct.Counter %8, ptr %4, align 8
  %9 = load i64, ptr %4, align 8
  ret i64 %9
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i64 @_Z6op.mul7Counter7Counter(%struct.Counter noundef %0, %struct.Counter noundef %1) #0 {
  %c1 = alloca %struct.Counter, align 8
  %c2 = alloca %struct.Counter, align 8
  %3 = alloca %struct.Counter, align 8
  %4 = alloca %struct.Counter, align 8
  store %struct.Counter %0, ptr %c1, align 8
  store %struct.Counter %1, ptr %c2, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %c1, i64 0, i32 0
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %c2, i64 0, i32 0
  %5 = load i64, ptr %value.addr1, align 8
  %6 = load i64, ptr %value.addr, align 8
  %7 = mul i64 %6, %5
  call void @_ZN7Counter4ctorEl(ptr noundef nonnull align 8 dereferenceable(8) %3, i64 noundef %7)
  %8 = load %struct.Counter, ptr %3, align 8
  store %struct.Counter %8, ptr %4, align 8
  %9 = load i64, ptr %4, align 8
  ret i64 %9
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i64 @_Z6op.div7Counter7Counter(%struct.Counter noundef %0, %struct.Counter noundef %1) #0 {
  %c1 = alloca %struct.Counter, align 8
  %c2 = alloca %struct.Counter, align 8
  %3 = alloca %struct.Counter, align 8
  %4 = alloca %struct.Counter, align 8
  store %struct.Counter %0, ptr %c1, align 8
  store %struct.Counter %1, ptr %c2, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %c1, i64 0, i32 0
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %c2, i64 0, i32 0
  %5 = load i64, ptr %value.addr1, align 8
  %6 = load i64, ptr %value.addr, align 8
  %7 = sdiv i64 %6, %5
  call void @_ZN7Counter4ctorEl(ptr noundef nonnull align 8 dereferenceable(8) %3, i64 noundef %7)
  %8 = load %struct.Counter, ptr %3, align 8
  store %struct.Counter %8, ptr %4, align 8
  %9 = load i64, ptr %4, align 8
  ret i64 %9
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i64 @_Z6op.shl7Counter7Counter(%struct.Counter noundef %0, %struct.Counter noundef %1) #0 {
  %c1 = alloca %struct.Counter, align 8
  %c2 = alloca %struct.Counter, align 8
  %3 = alloca %struct.Counter, align 8
  %4 = alloca %struct.Counter, align 8
  store %struct.Counter %0, ptr %c1, align 8
  store %struct.Counter %1, ptr %c2, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %c1, i64 0, i32 0
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %c2, i64 0, i32 0
  %5 = load i64, ptr %value.addr1, align 8
  %6 = load i64, ptr %value.addr, align 8
  %7 = shl i64 %6, %5
  call void @_ZN7Counter4ctorEl(ptr noundef nonnull align 8 dereferenceable(8) %3, i64 noundef %7)
  %8 = load %struct.Counter, ptr %3, align 8
  store %struct.Counter %8, ptr %4, align 8
  %9 = load i64, ptr %4, align 8
  ret i64 %9
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i64 @_Z6op.shr7Counter7Counter(%struct.Counter noundef %0, %struct.Counter noundef %1) #0 {
  %c1 = alloca %struct.Counter, align 8
  %c2 = alloca %struct.Counter, align 8
  %3 = alloca %struct.Counter, align 8
  %4 = alloca %struct.Counter, align 8
  store %struct.Counter %0, ptr %c1, align 8
  store %struct.Counter %1, ptr %c2, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %c1, i64 0, i32 0
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %c2, i64 0, i32 0
  %5 = load i64, ptr %value.addr1, align 8
  %6 = load i64, ptr %value.addr, align 8
  %7 = ashr i64 %6, %5
  call void @_ZN7Counter4ctorEl(ptr noundef nonnull align 8 dereferenceable(8) %3, i64 noundef %7)
  %8 = load %struct.Counter, ptr %3, align 8
  store %struct.Counter %8, ptr %4, align 8
  %9 = load i64, ptr %4, align 8
  ret i64 %9
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z12op.plusequalR7Counter7Counter(ptr noundef nonnull align 8 dereferenceable(8) %0, %struct.Counter noundef %1) #0 {
  %c1 = alloca ptr, align 8
  %c2 = alloca %struct.Counter, align 8
  store ptr %0, ptr %c1, align 8
  store %struct.Counter %1, ptr %c2, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %c2, i64 0, i32 0
  %3 = load ptr, ptr %c1, align 8
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %3, i64 0, i32 0
  %4 = load i64, ptr %value.addr, align 8
  %5 = load i64, ptr %value.addr1, align 8
  %6 = add i64 %5, %4
  store i64 %6, ptr %value.addr1, align 8
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z13op.minusequalR7Counter7Counter(ptr noundef nonnull align 8 dereferenceable(8) %0, %struct.Counter noundef %1) #0 {
  %c1 = alloca ptr, align 8
  %c2 = alloca %struct.Counter, align 8
  store ptr %0, ptr %c1, align 8
  store %struct.Counter %1, ptr %c2, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %c2, i64 0, i32 0
  %3 = load ptr, ptr %c1, align 8
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %3, i64 0, i32 0
  %4 = load i64, ptr %value.addr, align 8
  %5 = load i64, ptr %value.addr1, align 8
  %6 = sub i64 %5, %4
  store i64 %6, ptr %value.addr1, align 8
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z11op.mulequalR7Counter7Counter(ptr noundef nonnull align 8 dereferenceable(8) %0, %struct.Counter noundef %1) #0 {
  %c1 = alloca ptr, align 8
  %c2 = alloca %struct.Counter, align 8
  store ptr %0, ptr %c1, align 8
  store %struct.Counter %1, ptr %c2, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %c2, i64 0, i32 0
  %3 = load ptr, ptr %c1, align 8
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %3, i64 0, i32 0
  %4 = load i64, ptr %value.addr, align 8
  %5 = load i64, ptr %value.addr1, align 8
  %6 = mul i64 %5, %4
  store i64 %6, ptr %value.addr1, align 8
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z11op.divequalR7Counter7Counter(ptr noundef nonnull align 8 dereferenceable(8) %0, %struct.Counter noundef %1) #0 {
  %c1 = alloca ptr, align 8
  %c2 = alloca %struct.Counter, align 8
  store ptr %0, ptr %c1, align 8
  store %struct.Counter %1, ptr %c2, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %c2, i64 0, i32 0
  %3 = load ptr, ptr %c1, align 8
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %3, i64 0, i32 0
  %4 = load i64, ptr %value.addr, align 8
  %5 = load i64, ptr %value.addr1, align 8
  %6 = sdiv i64 %5, %4
  store i64 %6, ptr %value.addr1, align 8
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef nonnull ptr @_Z12op.subscriptR7Counterj(ptr noundef nonnull align 8 dereferenceable(8) %0, i32 noundef %1) #0 {
  %c = alloca ptr, align 8
  %summand = alloca i32, align 4
  store ptr %0, ptr %c, align 8
  store i32 %1, ptr %summand, align 4
  %3 = load ptr, ptr %c, align 8
  %value.addr = getelementptr inbounds %struct.Counter, ptr %3, i64 0, i32 0
  %4 = load i32, ptr %summand, align 4
  %5 = zext i32 %4 to i64
  %6 = load i64, ptr %value.addr, align 8
  %7 = add i64 %6, %5
  store i64 %7, ptr %value.addr, align 8
  %8 = load ptr, ptr %c, align 8
  %value.addr1 = getelementptr inbounds %struct.Counter, ptr %8, i64 0, i32 0
  ret ptr %value.addr1
}

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #1 {
  %counter1 = alloca %struct.Counter, align 8
  %counter2 = alloca %struct.Counter, align 8
  %counter3 = alloca %struct.Counter, align 8
  %counter4 = alloca %struct.Counter, align 8
  %counter5 = alloca %struct.Counter, align 8
  %counter6 = alloca %struct.Counter, align 8
  %counter7 = alloca %struct.Counter, align 8
  %counter8 = alloca %struct.Counter, align 8
  %res = alloca i64, align 8
  call void @_ZN7Counter4ctorEl(ptr noundef nonnull align 8 dereferenceable(8) %counter1, i64 noundef 2)
  call void @_ZN7Counter4ctorEl(ptr noundef nonnull align 8 dereferenceable(8) %counter2, i64 noundef 3)
  %1 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter1)
  %2 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i64 noundef %1)
  %3 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter2)
  %4 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i64 noundef %3)
  %5 = load %struct.Counter, ptr %counter1, align 8
  %6 = load %struct.Counter, ptr %counter2, align 8
  %7 = call i64 @_Z7op.plus7Counter7Counter(%struct.Counter %5, %struct.Counter %6)
  store i64 %7, ptr %counter3, align 8
  %8 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter3)
  %9 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2, i64 noundef %8)
  %10 = load %struct.Counter, ptr %counter3, align 8
  %11 = load %struct.Counter, ptr %counter2, align 8
  %12 = call i64 @_Z8op.minus7Counter7Counter(%struct.Counter %10, %struct.Counter %11)
  store i64 %12, ptr %counter4, align 8
  %13 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter4)
  %14 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.3, i64 noundef %13)
  %15 = load %struct.Counter, ptr %counter4, align 8
  %16 = load %struct.Counter, ptr %counter2, align 8
  %17 = call i64 @_Z6op.mul7Counter7Counter(%struct.Counter %15, %struct.Counter %16)
  store i64 %17, ptr %counter5, align 8
  %18 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter5)
  %19 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.4, i64 noundef %18)
  %20 = load %struct.Counter, ptr %counter5, align 8
  %21 = load %struct.Counter, ptr %counter2, align 8
  %22 = call i64 @_Z6op.div7Counter7Counter(%struct.Counter %20, %struct.Counter %21)
  store i64 %22, ptr %counter6, align 8
  %23 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter6)
  %24 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.5, i64 noundef %23)
  %25 = load %struct.Counter, ptr %counter6, align 8
  %26 = load %struct.Counter, ptr %counter2, align 8
  %27 = call i64 @_Z6op.shl7Counter7Counter(%struct.Counter %25, %struct.Counter %26)
  store i64 %27, ptr %counter7, align 8
  %28 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter7)
  %29 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.6, i64 noundef %28)
  %30 = load %struct.Counter, ptr %counter7, align 8
  %31 = load %struct.Counter, ptr %counter2, align 8
  %32 = call i64 @_Z6op.shr7Counter7Counter(%struct.Counter %30, %struct.Counter %31)
  store i64 %32, ptr %counter8, align 8
  %33 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter8)
  %34 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.7, i64 noundef %33)
  %35 = load %struct.Counter, ptr %counter2, align 8
  call void @_Z12op.plusequalR7Counter7Counter(ptr %counter8, %struct.Counter %35)
  %36 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter8)
  %37 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.8, i64 noundef %36)
  %38 = load %struct.Counter, ptr %counter2, align 8
  call void @_Z13op.minusequalR7Counter7Counter(ptr %counter8, %struct.Counter %38)
  %39 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter8)
  %40 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.9, i64 noundef %39)
  %41 = load %struct.Counter, ptr %counter2, align 8
  call void @_Z11op.mulequalR7Counter7Counter(ptr %counter8, %struct.Counter %41)
  %42 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter8)
  %43 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.10, i64 noundef %42)
  %44 = load %struct.Counter, ptr %counter2, align 8
  call void @_Z11op.divequalR7Counter7Counter(ptr %counter8, %struct.Counter %44)
  %45 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter8)
  %46 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.11, i64 noundef %45)
  %47 = call ptr @_Z12op.subscriptR7Counterj(ptr %counter8, i32 12)
  %48 = load i64, ptr %47, align 8
  store i64 %48, ptr %res, align 8
  %49 = load i64, ptr %res, align 8
  %50 = icmp eq i64 %49, 14
  br i1 %50, label %assert.exit.L86, label %assert.then.L86, !prof !5

assert.then.L86:                                  ; preds = %0
  %51 = call ptr @__acrt_iob_func(i32 2)
  %52 = call i32 (ptr, ptr, ...) @fprintf(ptr %51, ptr @anon.string.0)
  call void @exit(i32 1)
  unreachable

assert.exit.L86:                                  ; preds = %0
  %53 = call noundef i64 @_ZN7Counter8getValueEv(ptr noundef nonnull align 8 dereferenceable(8) %counter8)
  %54 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.12, i64 noundef %53)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: nofree
declare noundef i32 @fprintf(ptr noundef captures(none), ptr noundef readonly captures(none), ...) local_unnamed_addr #3

; Function Attrs: nounwind
declare noundef ptr @__acrt_iob_func(i32 noundef) #4

; Function Attrs: cold noreturn nounwind
declare void @exit(i32) #5

attributes #0 = { noinline nounwind optnone uwtable }
attributes #1 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #2 = { nofree nounwind }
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
!5 = !{!"branch_weights", i32 1048575, i32 1}
