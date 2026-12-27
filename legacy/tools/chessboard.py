class MyChessboard:
    def __init__(self, board, array=None):
        """
        -> 初始化棋盘
        """

        if array is not None or board is None:
            self.array = array
            self.board = []
            for _ in range(4):
                self.board += [(0, True) for i in range(4)]
                self.board += [(0, False) for i in range(4)]
            return
        elif board is not None:
            self.array = board.array
        if isinstance(board, MyChessboard):
            self.board = board.board[:]
        else:
            self.board = [(board.getValue((y, x)), board.getBelong((y, x))) for y in range(4) for x in
                          range(8)]  # 棋盘所有棋子

    def add(self, belong, position, value=1):
        """
        -> 在指定位置下棋
        """
        belong = position[1] < 8 // 2  # 重定义棋子的归属
        self.board[position[1] + position[0] * 8] = (value, belong)

    # XZH的旧版move
    def _move(self, belong, direction):
        """
        -> 向指定方向合并, 返回是否变化
        """

        def move_one(y, x, eaten):  # 移动单个子
            if not self.board[x + y * 8][0] or self.board[x + y * 8][1] != belong:  # 空格或非我方棋子
                return False
            bias = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # 不同方向的偏移量
            y_, x_ = y, x
            next_y, next_x = y_ + bias[direction][0], x_ + bias[direction][1]
            while 0 <= next_y < 4 and 0 <= next_x < 8 and \
                    not self.board[next_x + next_y * 8][0] and \
                    belong == self.board[next_x + next_y * 8][1]:  # 是我方空格
                y_, x_ = next_y, next_x
                next_y, next_x = y_ + bias[direction][0], x_ + bias[direction][1]
            if 0 <= next_y < 4 and 0 <= next_x < 8 and \
                    self.board[x + y * 8][0] == self.board[next_x + next_y * 8][0] and (
                    next_x, next_y) not in eaten:  # 满足吃棋条件
                eaten.add((next_x, next_y))
                # 清空原来的位置
                self.board[x + y * 8] = (0, x < 8 // 2)
                # 合并新的子
                self.board[next_x + next_y * 8] = (self.board[next_x + next_y * 8][0] + 1, belong)
                return True
            elif y_ != y or x_ != x:  # 不吃棋但移动了
                value = self.board[x + y * 8][0]
                # 清空原来的位置
                self.board[x + y * 8] = (0, x < 8 // 2)
                # 占领新的的位置
                self.board[x_ + y_ * 8] = (value, belong)
                return True
            else:  # 没有移动
                return False

        eaten = set()
        change = False
        if direction == 0:
            for x in range(8):
                for y in range(4):
                    if move_one(y, x, eaten): change = True
        elif direction == 1:
            for x in range(8):
                for y in range(4 - 1, -1, -1):
                    if move_one(y, x, eaten): change = True
        elif direction == 2:
            for y in range(4):
                for x in range(8):
                    if move_one(y, x, eaten): change = True
        elif direction == 3:
            for y in range(4):
                for x in range(8 - 1, -1, -1):
                    if move_one(y, x, eaten): change = True

        return change

    # CYB的新版move
    def move(self, belong, direction):
        """
        -> 向指定方向合并, 返回是否变化
        0, 1, 2, 3 分别代指 上, 下, 左, 右
        每个self.board上的 (8y+x) 格都是 (log_2 绝对Value, belong) 的tuple

        """

        change = False  # 返回是否变化

        if belong:  # 先手移动
            if direction == 0:  # 向上移动


                for x in range(4):  # 枚举先手的列
                    tempValue, tempY = -1, -8  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY += 8  # 固定格上移
                                    self.board[tempY + x] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(tempY + 8, eightY, 8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                    if tempY != -8:  # 如果不是一列空的
                        for _ in range(tempY + 8, 32, 8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, True)  # 填

                for x in range(4, 8):  # 枚举后手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[eightY + x] = (0, False)  # 扫描格变空
                            self.board[eightY - 8 + x] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值


            elif direction == 1:  # 向下移动


                for x in range(4):  # 枚举先手的列
                    tempValue, tempY = -1, 32  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY -= 8  # 固定格下移
                                    self.board[tempY + x] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(tempY - 8, eightY, -8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                    if tempY != 32:  # 如果不是一列空的
                        for _ in range(tempY - 8, -8, -8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, True)  # 填

                for x in range(4, 8):  # 枚举后手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[eightY + x] = (0, False)  # 扫描格变空
                            self.board[eightY + 8 + x] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值


            elif direction == 2:  # 向左移动, 采用新的


                for eightY in range(0, 32, 8):  # 枚举行
                    tempValue, tempX = -1, -1  # 设置临时固定格
                    if self.board[eightY + 4][1]:
                        upBound = 5
                    else:
                        upBound = 4
                    for x in range(upBound):  # 从左至右枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX += 1  # 固定格上移
                                    self.board[eightY + tempX] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(tempX + 1, x):  # 填充固定格到扫描格之间的位置
                                    self.board[eightY + _] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                    if tempX != -1:  # 如果不是一列空的
                        for _ in range(tempX + 1, 4):  # 填充固定格到棋盘边缘
                            self.board[eightY + _] = (0, True)  # 填
                        if tempX < 4 and upBound == 5:  # 第五格退出先手棋子后属于对方
                            self.board[eightY + 4] = (0, False)  # 填
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY + 4, eightY + 8):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, False)  # 扫描格变空
                            self.board[xPlus - 1] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值


            elif direction == 3:  # 向右移动


                for eightY in range(0, 32, 8):  # 枚举行
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY + 7, eightY + 3, -1):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, False)  # 扫描格变空
                            self.board[xPlus + 1] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值

                    tempValue, tempX = self.board[eightY + 4][0], 4  # 设置临时固定格
                    if tempValue == 0:
                        tempValue = -1
                    for x in range(3, -1, -1):  # 从右至左枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -2  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX -= 1  # 固定格左移
                                    self.board[eightY + tempX] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(eightY + x + 1, eightY + tempX):  # 填充固定格到扫描格之间的位置
                                    self.board[_] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                    if not(tempX == 4 and tempValue == -1):  # 如果不是一列空的
                        for _ in range(eightY, eightY + tempX):  # 填充固定格到棋盘边缘
                            self.board[_] = (0, True)  # 填


        else:  # 后手移动
            if direction == 0:  # 向上移动


                for x in range(4, 8):  # 枚举后手的列
                    tempValue, tempY = -1, -8  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(tempY + 8, eightY, 8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY += 8  # 固定格上移
                                    self.board[tempY + x] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if tempY != -8:  # 如果不是一列空的
                        for _ in range(tempY + 8, 32, 8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, False)  # 填

                for x in range(4):  # 枚举先手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为后手方且可吃
                            self.board[eightY + x] = (0, True)  # 扫描格变空
                            self.board[eightY - 8 + x] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值


            elif direction == 1:  # 向下移动


                for x in range(4, 8):  # 枚举后手的列
                    tempValue, tempY = -1, 32  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(tempY - 8, eightY, -8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY -= 8  # 固定格下移
                                    self.board[tempY + x] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if tempY != 32:  # 如果不是一列空的
                        for _ in range(tempY - 8, -8, -8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, False)  # 填

                for x in range(4):  # 枚举先手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[eightY + x] = (0, True)  # 扫描格变空
                            self.board[eightY + 8 + x] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值


            elif direction == 2:  # 向左移动


                for eightY in range(0, 32, 8):  # 枚举行
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY, eightY + 4):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, True)  # 扫描格变空
                            self.board[xPlus - 1] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值

                    tempValue, tempX = self.board[eightY + 3][0], 3  # 设置临时固定格
                    if tempValue == 0:
                        tempValue = -1
                    for x in range(4, 8):  # 从左至右枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(eightY + tempX + 1, eightY + x):  # 填充固定格到扫描格之间的位置
                                    self.board[_] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -2  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX += 1  # 固定格左移
                                    self.board[eightY + tempX] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if not(tempX == 3 and tempValue == -1):  # 如果不是一列空的
                        for _ in range(eightY + tempX + 1, eightY + 8):  # 填充固定格到棋盘边缘
                            self.board[_] = (0, False)  # 填


            elif direction == 3:  # 向右移动


                for eightY in range(0, 32, 8):  # 枚举行
                    tempValue, tempX = -1, 8  # 设置临时固定格
                    if self.board[eightY + 3][1]:
                        upBound = 3
                    else:
                        upBound = 2
                    for x in range(7, upBound, -1):  # 从左至右枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(eightY + x + 1, eightY + tempX):  # 填充固定格到扫描格之间的位置
                                    self.board[_] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX -= 1  # 固定格左移
                                    self.board[eightY + tempX] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if tempX != 8:  # 如果不是一列空的
                        for _ in range(4, tempX):  # 填充固定格到棋盘边缘
                            self.board[eightY + _] = (0, False)  # 填
                        if tempX > 3 and upBound == 2:  # 第三格退出先手棋子后属于对方
                            self.board[eightY + 3] = (0, True)  # 填
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY + 3, eightY - 1, -1):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, True)  # 扫描格变空
                            self.board[xPlus + 1] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值


        return change

    def getBelong(self, position):
        """
        -> 返回归属
        """
        return self.board[position[1] + position[0] * 8][1]

    def getValue(self, position):
        """
        -> 返回数值
        """
        return self.board[position[1] + position[0] * 8][0]

    def getNone(self, belong):
        """
        -> 返回某方的全部空位列表
        """
        return [(row, column) for row in range(4) for column in range(8 // 2) if self.board[column + row * 8][0] == 0] \
               if belong else \
                [(row, column) for row in range(4) for column in range(8 // 2, 8) if self.board[column + row * 8][0] == 0]

    def getNext(self, belong, currentRound):
        """
        -> 根据随机序列得到在本方领域允许下棋的位置
        """
        available = [(row, column) for row in range(4) for column in range(8) \
                if ((column < 8 // 2) == belong) and self.board[column + row * 8][0] == 0]
        if not belong: available.reverse()  # 后手序列翻转
        return available[self.array[currentRound] % len(available)] if available != [] else ()

    def copy(self):
        """
        -> 返回一个对象拷贝
        """
        new = MyChessboard(self)
        return new

    def __repr__(self):
        """
        -> 打印棋盘, + 代表先手, - 代表后手
        """
        string = ''
        for t in range(4 * 8):
            string += ('+' if self.board[t][1] else '-') + str(self.board[t][0]).zfill(2) + ' '
            if (t + 1) % 8 == 0:
                string += '\n'
        return string

    __str__ = __repr__

    # 塞进来的东西
    def oppoPosition(self, currentPlayer):  # 输入盘面, 判断最危险的对立
        oppoSet = set()
        if currentPlayer:
            xRange = range(3, 8)
            xRange2 = range(4, 8)
        else:
            xRange = range(5)
            xRange2 = range(4)

        for eightY in range(0, 32, 8):
            alarmX, alarmValue, alarmBelong = -1, -1, None
            for x in xRange:
                tempValue, tempBelong = self.board[eightY + x]
                if tempValue > 4:
                    if alarmValue == tempValue and alarmBelong != tempBelong:
                        for _ in range(alarmX + 1, x):
                            oppoSet.add((eightY // 8, _))
                if tempValue > 0:
                    alarmX, alarmValue, alarmBelong = x, tempValue, tempBelong
        for x in xRange2:
            alarmEightY, alarmValue, alarmBelong = -8, -1, None
            for eightY in range(0, 32, 8):
                tempValue, tempBelong = self.board[eightY + x]
                if tempValue > 4:
                    if alarmValue == tempValue and alarmBelong != tempBelong:
                        for _ in range(alarmEightY // 8 + 1, eightY // 8):
                            oppoSet.add((_, x))
                if tempValue > 0:
                    alarmEightY, alarmValue, alarmBelong = eightY, tempValue, tempBelong
        return list(oppoSet)

    def getPosList(self, isFirst, currentPlayer, currentRound):
        posList = self.oppoPosition(currentPlayer)
        if currentPlayer == isFirst and posList:
            return posList # 发现危险对立直接返回

        # 寻找可能较优的在对方棋盘落子的位点并加入搜索
        # TODO:优化向对方落子或防止对方向己方落子的策略，包括增加考虑的情况、优化算法效率、减少不必要的情况
        Nones = self.getNone(not currentPlayer)
        for (y, x) in Nones:
            # 寻找能堵塞对方移动的位点
            if (y - 1 < 0 or self.board[(y - 1) * 8 + x][0] not in (0, 1)) \
                    and (y + 1 >= 4 or self.board[(y + 1) * 8 + x][0] not in (0, 1)) \
                    and (x - 1 < 0 or self.board[y * 8 + (x - 1)][0] not in (0, 1)) \
                    and (x + 1 >= 8 or self.board[y * 8 + (x + 1)][0] not in (0, 1)):
                posList.append((y, x))
                continue

        Next = self.getNext(currentPlayer, currentRound)
        posList += [Next] if Next != () else []  # 己方落子位置

        lenNonself = len(Nones)
        if lenNonself:  # 当被迫落子，或者即将生成的子恰位于对立处，往对方落子的情况随机加一个
            if posList == []:
                posList.append(Nones[0])
            elif Next != ():
                up, down, left, right = (-1, None), (-1, None), (-1, None), (-1, None)
                for y in range(Next[0] - 1, -1, -1):
                    if self.board[y * 8 + Next[1]][0]:
                        up = self.board[y * 8 + Next[1]]
                        break
                for y in range(Next[0] + 1, 4):
                    if self.board[y * 8 + Next[1]][0]:
                        down = self.board[y * 8 + Next[1]]
                        break
                for x in range(Next[1] - 1, -1, -1):
                    if self.board[Next[0] * 8 + x][0]:
                        left = self.board[Next[0] * 8 + x]
                        break
                    elif self.board[Next[0] * 8 + x][1] != currentPlayer:
                        break
                for x in range(Next[1] + 1, 8):
                    if self.board[Next[0] * 8 + x][0]:
                        right = self.board[Next[0] * 8 + x]
                        break
                    elif self.board[Next[0] * 8 + x][1] != currentPlayer:
                        break
                if (up[0] != -1 and down[0] != -1 and up[0] == down[0] and up[1] != down[1]) \
                   or (left[0] != -1 and right[0] != -1 and left[0] == right[0] and left[1] != right[1]):
                    posList.append(Nones[0])
        return posList

    def evaluate(self, isFirst):
        """
        评估一个盘面的价值函数
        :param time:系统剩余思考时间，影响价值判断
        :return: 盘面的价值
        """
        value = 0
        for y in range(4):
            for x in range(8):
                chessValue, chessBelong = self.board[y * 8 + x]
                if chessValue == 0:
                    continue
                isMyChess = (chessBelong == isFirst)
                inMySide = (x < 4) if isFirst else (x > 3)  # 棋子在我方
                inMyDeep = (x < 3) if isFirst else (x > 5)  # 棋子在我方后两列
                valuePlus = (1 if isMyChess else -1) * 2.5 ** chessValue
                # TODO：优化计算每个子价值的公式，可能考虑随时间、局数、盘面情况变化

                if inMySide ^ isMyChess:  # 当棋子入侵对方或我方被入侵时增大价值，增强进攻性
                    valuePlus *= 4
                if (not isMyChess) and inMyDeep:  # 当棋子处在我方内部时增大价值，增强防守性
                    valuePlus *= 2
                if chessValue >= 2 and \
                   ((y - 1 >= 0 and self.board[(y - 1) * 8 + x] == (chessValue, chessBelong)) \
                   or (y + 1 < 4 and self.board[(y + 1) * 8 + x] == (chessValue, chessBelong)) \
                   or (x - 1 >= 0 and self.board[y * 8 + (x - 1)] == (chessValue, chessBelong)) \
                   or (x + 1 < 8 and self.board[y * 8 + (x + 1)] == (chessValue, chessBelong))): # 相同子相邻加成，增强种田力
                    valuePlus *= 1.25

                # TODO:寻找更好的进攻策略的参数，可能考虑随时间、局数、盘面情况变化
                # TODO：寻找更好的合并策略，尤其在己方劣势时
                # TODO：寻找防止己方大子在中线围堵但不合并的方案
                value += valuePlus
        return value
